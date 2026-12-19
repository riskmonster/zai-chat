"""Tool dispatch: template resolution, registry and invoke execution."""

import asyncio
import logging
import re
from collections.abc import Iterable, Mapping
from uuid import UUID

from app.capabilities.prompts import SkillManifest, get_skill_manifest
from app.capabilities.tools.base import Tool, ToolContext, ToolResult
from app.capabilities.tools.runtime.rules import (
    InvokeAction,
    RouteConfigError,
    get_route_table,
)
from app.core.config import get_settings
from app.core.events import RunEventPublisher
from app.db.session import async_session_factory
from app.repositories.chat.tool_invocations import (
    finish_tool_invocation,
    start_tool_invocation,
)

logger = logging.getLogger(__name__)

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_.]*)\s*\}\}")


def _lookup_placeholder(name: str, ctx: ToolContext) -> object:
    if name == "question":
        return ctx.question
    if name == "skill_id":
        return ctx.skill_id
    if name == "sub_skill_id":
        return ctx.sub_skill_id
    if name == "run_id":
        return str(ctx.run_id)
    if name == "user_id":
        return str(ctx.user_id)
    if name.startswith("params."):
        return ctx.params.get(name.removeprefix("params."))
    return None


def resolve_template(value: object, ctx: ToolContext) -> object:
    if not isinstance(value, str):
        return value
    matches = list(PLACEHOLDER_PATTERN.finditer(value))
    if not matches:
        return value
    if len(matches) == 1 and matches[0].span() == (0, len(value)):
        return _lookup_placeholder(matches[0].group(1), ctx)

    def _replace(match: re.Match[str]) -> str:
        resolved = _lookup_placeholder(match.group(1), ctx)
        if resolved is None:
            return ""
        if isinstance(resolved, str):
            return resolved
        if isinstance(resolved, bool):
            return "true" if resolved else "false"
        return str(resolved)

    return PLACEHOLDER_PATTERN.sub(_replace, value)


def resolve_args(
    args: Mapping[str, object],
    ctx: ToolContext,
) -> dict[str, object]:
    resolved: dict[str, object] = {}
    for key, value in args.items():
        item = resolve_template(value, ctx)
        if item is not None:
            resolved[key] = item
    return resolved


# ---------------------------------------------------------------------------
# Registry + dispatcher
# ---------------------------------------------------------------------------


class ToolRegistry:
    def __init__(self, tools: Iterable[Tool] = ()) -> None:
        self._tools: dict[str, Tool] = {}
        for tool in tools:
            if tool.tool_id in self._tools:
                raise RouteConfigError(f"duplicate tool_id: {tool.tool_id}")
            self._tools[tool.tool_id] = tool

    def get(self, tool_id: str) -> Tool | None:
        return self._tools.get(tool_id)

    async def aclose(self) -> None:
        for tool in self._tools.values():
            try:
                await tool.aclose()
            except Exception:
                logger.exception("tool close failed: %s", tool.tool_id)


def tool_allowed(
    manifest: SkillManifest | None,
    tool_id: str,
    sub_skill_id: str | None = None,
) -> bool:
    if manifest is None:
        return False
    return tool_id in manifest.tools_for_prompt(sub_skill_id)


async def _record_invocation(
    *,
    run_id: UUID,
    tool_id: str,
    tool_version: str,
    args: Mapping[str, object],
    result: ToolResult,
    duration_ms: int,
) -> None:
    async with async_session_factory() as session, session.begin():
        invocation = await start_tool_invocation(
            session,
            run_id=run_id,
            tool_name=tool_id,
            arguments=dict(args),
            tool_version=tool_version,
        )
        await finish_tool_invocation(
            invocation,
            status=result.status,
            result_summary=result.summary,
            duration_ms=duration_ms,
            error_code=result.error_code,
        )


async def _execute_invoke(
    action: InvokeAction,
    *,
    ctx: ToolContext,
    manifest: SkillManifest | None,
    registry: ToolRegistry,
    publisher: RunEventPublisher,
) -> str | None:
    tool = registry.get(action.tool_id)
    message_id = ctx.assistant_message_id
    if tool is None:
        logger.error("route rule references unknown tool: %s", action.tool_id)
        await publisher.publish(
            run_id=ctx.run_id,
            event_type="tool",
            message_id=message_id,
            data={"tool": action.tool_id, "status": "failed", "code": "TOOL_NOT_FOUND"},
        )
        return action.error_note
    if not tool_allowed(manifest, action.tool_id, ctx.sub_skill_id):
        logger.warning(
            "tool %s not declared by skill %s prompt tools (sub_skill=%s)",
            action.tool_id,
            ctx.skill_id,
            ctx.sub_skill_id,
        )
        await publisher.publish(
            run_id=ctx.run_id,
            event_type="tool",
            message_id=message_id,
            data={"tool": action.tool_id, "status": "failed", "code": "TOOL_NOT_ALLOWED"},
        )
        return None

    args = resolve_args(action.args, ctx)
    started = asyncio.get_running_loop().time()
    result: ToolResult
    try:
        async with asyncio.timeout(tool.timeout_seconds):
            result = await tool.invoke(ctx, args)
    except TimeoutError:
        result = ToolResult(
            note=None,
            status="failed",
            error_code="TOOL_TIMEOUT",
            summary={"timeoutSeconds": tool.timeout_seconds},
        )
    except Exception:
        logger.exception("tool invoke failed: %s", action.tool_id)
        result = ToolResult(
            note=None,
            status="failed",
            error_code="TOOL_INVOKE_FAILED",
            summary={},
        )
    duration_ms = max(0, round((asyncio.get_running_loop().time() - started) * 1000))

    try:
        await _record_invocation(
            run_id=ctx.run_id,
            tool_id=action.tool_id,
            tool_version=tool.version,
            args=args,
            result=result,
            duration_ms=duration_ms,
        )
    except Exception:
        logger.exception("tool invocation persist failed: %s", action.tool_id)

    event_data: dict[str, object] = {
        "tool": action.tool_id,
        "status": result.status,
    }
    if result.error_code is not None:
        event_data["code"] = result.error_code
    await publisher.publish(
        run_id=ctx.run_id,
        event_type="tool",
        message_id=message_id,
        data=event_data,
    )

    if result.status == "failed":
        return action.error_note
    if result.note is None:
        return None
    if action.note_template is None:
        return result.note
    return _render_note_template(action.note_template, ctx, result.note)


def _render_note_template(template: str, ctx: ToolContext, result_note: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name == "result":
            return result_note
        resolved = _lookup_placeholder(name, ctx)
        if resolved is None:
            return ""
        if isinstance(resolved, str):
            return resolved
        if isinstance(resolved, bool):
            return "true" if resolved else "false"
        return str(resolved)

    return PLACEHOLDER_PATTERN.sub(_replace, template)


def converge_tool_notes(collected: list[tuple[str, str]]) -> list[str]:
    """Deduplicate, truncate and budget-cap rendered tool notes.

    ``collected`` pairs each note with the ``tool_id`` that produced it; rules
    are evaluated in declaration order so earlier rules win the budget.
    """
    settings = get_settings()
    seen: set[str] = set()
    notes: list[str] = []
    total = 0
    for tool_id, note in collected:
        if tool_id in seen:
            continue
        seen.add(tool_id)
        text = note
        if len(text) > settings.tool_note_max_chars:
            text = text[: settings.tool_note_max_chars] + "\n…[已截断]"
        if total + len(text) > settings.tool_notes_total_chars:
            logger.warning(
                "tool notes budget %d exceeded, dropping note from %s",
                settings.tool_notes_total_chars,
                tool_id,
            )
            continue
        total += len(text)
        notes.append(text)
    return notes


async def dispatch_run_tools(
    ctx: ToolContext,
    *,
    registry: ToolRegistry,
    publisher: RunEventPublisher,
) -> list[str]:
    """Evaluate route rules and return context notes for matched tools."""
    manifest = get_skill_manifest(ctx.skill_id)
    collected: list[tuple[str, str]] = []
    for rule in get_route_table().rules:
        try:
            matched = rule.when.matches(ctx)
        except Exception:
            logger.exception("route rule %s evaluation failed", rule.rule_id)
            continue
        if not matched:
            continue
        for action in rule.actions:
            note = await _execute_invoke(
                action,
                ctx=ctx,
                manifest=manifest,
                registry=registry,
                publisher=publisher,
            )
            if note:
                collected.append((action.tool_id, note))
    return converge_tool_notes(collected)
