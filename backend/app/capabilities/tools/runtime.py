"""Declarative tool routing runtime.

``config/tools/rules.yaml`` is compiled into a small AST of match/action
nodes and hot-reloaded on mtime changes. For every generation run the
dispatcher evaluates each rule's ``when`` condition against the
:class:`ToolContext`; matched ``invoke`` actions run through a uniform
executor that owns tool_invocations persistence, SSE ``tool`` events,
timeouts and failure degradation.
"""

import asyncio
import logging
import re
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, cast
from uuid import UUID

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.capabilities.prompts import SkillManifest, get_skill_manifest
from app.capabilities.tools.base import Tool, ToolContext, ToolResult
from app.core.config import get_settings
from app.db.session import async_session_factory
from app.repositories.tool_invocations import (
    finish_tool_invocation,
    start_tool_invocation,
)
from app.services.run_events import RunEventPublisher

logger = logging.getLogger(__name__)

RULES_PATH = Path(__file__).resolve().parents[3] / "config" / "tools" / "rules.yaml"

PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_.]*)\s*\}\}")

MAX_RULES = 100
MAX_KEYWORD_PATTERNS = 50


class RouteConfigError(ValueError):
    """Raised when rules.yaml is malformed."""


# ---------------------------------------------------------------------------
# Condition AST
# ---------------------------------------------------------------------------


class Condition(Protocol):
    def matches(self, ctx: ToolContext) -> bool: ...


@dataclass(frozen=True, slots=True)
class AllOf:
    children: tuple[Condition, ...]

    def matches(self, ctx: ToolContext) -> bool:
        return all(child.matches(ctx) for child in self.children)


@dataclass(frozen=True, slots=True)
class AnyOf:
    children: tuple[Condition, ...]

    def matches(self, ctx: ToolContext) -> bool:
        return any(child.matches(ctx) for child in self.children)


@dataclass(frozen=True, slots=True)
class NotOf:
    child: Condition

    def matches(self, ctx: ToolContext) -> bool:
        return not self.child.matches(ctx)


@dataclass(frozen=True, slots=True)
class SkillIn:
    skill_ids: frozenset[str]

    def matches(self, ctx: ToolContext) -> bool:
        return ctx.skill_id in self.skill_ids


@dataclass(frozen=True, slots=True)
class SubSkillIs:
    sub_skill_id: str | None

    def matches(self, ctx: ToolContext) -> bool:
        return ctx.sub_skill_id == self.sub_skill_id


@dataclass(frozen=True, slots=True)
class ParamExists:
    key: str

    def matches(self, ctx: ToolContext) -> bool:
        return self.key in ctx.params


@dataclass(frozen=True, slots=True)
class ParamEq:
    key: str
    value: object

    def matches(self, ctx: ToolContext) -> bool:
        return ctx.params.get(self.key) == self.value


@dataclass(frozen=True, slots=True)
class KeywordAny:
    patterns: tuple[re.Pattern[str], ...]

    def matches(self, ctx: ToolContext) -> bool:
        return any(pattern.search(ctx.question) for pattern in self.patterns)


def _compile_condition(raw: object, *, source: str) -> Condition:
    if not isinstance(raw, dict):
        raise RouteConfigError(f"{source}: 'when' must be a mapping")
    raw_map = cast("dict[str, object]", raw)
    if len(raw_map) != 1:
        raise RouteConfigError(f"{source}: condition must have exactly one operator")
    op, value = next(iter(raw_map.items()))
    child_source = f"{source}.{op}"
    if op == "all":
        children = _compile_condition_list(value, source=child_source)
        return AllOf(children=tuple(children))
    if op == "any":
        children = _compile_condition_list(value, source=child_source)
        return AnyOf(children=tuple(children))
    if op == "not":
        return NotOf(child=_compile_condition(value, source=child_source))
    if op == "skill_in":
        items = cast("list[object]", value) if isinstance(value, list) else []
        if not items or not all(isinstance(item, str) for item in items):
            raise RouteConfigError(f"{child_source}: expected list of skill ids")
        return SkillIn(skill_ids=frozenset(cast("list[str]", items)))
    if op == "sub_skill_is":
        if value is not None and not isinstance(value, str):
            raise RouteConfigError(f"{child_source}: expected string or null")
        return SubSkillIs(sub_skill_id=value)
    if op == "param_exists":
        if not isinstance(value, str):
            raise RouteConfigError(f"{child_source}: expected param key string")
        return ParamExists(key=value)
    if op == "param_eq":
        mapping = cast("dict[str, object]", value) if isinstance(value, dict) else {}
        if len(mapping) != 1:
            raise RouteConfigError(f"{child_source}: expected {{key: value}} mapping")
        key, expected = next(iter(mapping.items()))
        return ParamEq(key=key, value=expected)
    if op == "keyword_any":
        items = cast("list[object]", value) if isinstance(value, list) else []
        if not items:
            raise RouteConfigError(f"{child_source}: expected non-empty pattern list")
        if len(items) > MAX_KEYWORD_PATTERNS:
            raise RouteConfigError(f"{child_source}: too many patterns")
        patterns: list[re.Pattern[str]] = []
        for item in items:
            if not isinstance(item, str):
                raise RouteConfigError(f"{child_source}: patterns must be strings")
            try:
                patterns.append(re.compile(item))
            except re.error as error:
                raise RouteConfigError(f"{child_source}: bad regex {item!r}") from error
        return KeywordAny(patterns=tuple(patterns))
    raise RouteConfigError(f"{source}: unknown condition operator {op!r}")


def _compile_condition_list(raw: object, *, source: str) -> list[Condition]:
    if not isinstance(raw, list) or not raw:
        raise RouteConfigError(f"{source}: expected non-empty condition list")
    return [
        _compile_condition(item, source=f"{source}[{index}]")
        for index, item in enumerate(cast("list[object]", raw))
    ]


# ---------------------------------------------------------------------------
# Action AST + rule schema
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class InvokeAction:
    tool_id: str
    args: Mapping[str, object]
    note_template: str | None
    error_note: str | None


@dataclass(frozen=True, slots=True)
class RouteRule:
    rule_id: str
    description: str
    when: Condition
    actions: tuple[InvokeAction, ...]


class InvokeSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str = Field(min_length=1, max_length=128)
    args: dict[str, object] = Field(default_factory=dict)
    note_template: str | None = Field(default=None, max_length=4000)
    error_note: str | None = Field(default=None, max_length=2000)


class RuleSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")
    description: str = Field(default="", max_length=500)
    enabled: bool = True
    when: dict[str, object]
    then: list[dict[str, object]] = Field(min_length=1)


class RouteTableSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = 1
    rules: list[RuleSpec] = []


def _compile_actions(raw: object, *, source: str) -> tuple[InvokeAction, ...]:
    if not isinstance(raw, list):
        raise RouteConfigError(f"{source}: 'then' must be a list")
    actions: list[InvokeAction] = []
    for index, item in enumerate(cast("list[object]", raw)):
        item_source = f"{source}.then[{index}]"
        if not isinstance(item, dict) or set(cast("dict[str, object]", item)) != {"invoke"}:
            raise RouteConfigError(f"{item_source}: action must be an 'invoke' mapping")
        try:
            spec = InvokeSpec.model_validate(cast("dict[str, object]", item)["invoke"])
        except ValidationError as error:
            raise RouteConfigError(f"{item_source}: invalid invoke spec: {error}") from error
        actions.append(
            InvokeAction(
                tool_id=spec.tool,
                args=spec.args,
                note_template=spec.note_template,
                error_note=spec.error_note,
            )
        )
    return tuple(actions)


def compile_route_table(text: str, *, source: str) -> tuple[RouteRule, ...]:
    raw = cast("object", yaml.safe_load(text) or {})
    if not isinstance(raw, dict):
        raise RouteConfigError(f"{source}: top-level must be a mapping")
    raw_map = {
        key: value
        for key, value in cast("dict[str, object]", raw).items()
        if not key.startswith("x-")
    }
    try:
        spec = RouteTableSpec.model_validate(raw_map)
    except ValidationError as error:
        raise RouteConfigError(f"{source}: invalid rules: {error}") from error
    if len(spec.rules) > MAX_RULES:
        raise RouteConfigError(f"{source}: too many rules (max {MAX_RULES})")
    rules: list[RouteRule] = []
    seen: set[str] = set()
    for rule in spec.rules:
        rule_source = f"{source}.rules[{rule.id}]"
        if rule.id in seen:
            raise RouteConfigError(f"{rule_source}: duplicate rule id")
        seen.add(rule.id)
        rules.append(
            RouteRule(
                rule_id=rule.id,
                description=rule.description,
                when=_compile_condition(rule.when, source=f"{rule_source}.when"),
                actions=_compile_actions(rule.then, source=rule_source),
            )
        )
    return tuple(rules)


@dataclass(frozen=True, slots=True)
class RouteTableSnapshot:
    rules: tuple[RouteRule, ...]


def load_route_table(path: Path) -> RouteTableSnapshot:
    text = path.read_text(encoding="utf-8")
    return RouteTableSnapshot(rules=compile_route_table(text, source=str(path)))


class RouteTableCache:
    """mtime hot-reload cache; keeps the last good table on failure."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._stamp: tuple[int, int] | None = None
        self._snapshot: RouteTableSnapshot | None = None

    def snapshot(self) -> RouteTableSnapshot:
        with self._lock:
            try:
                stat = self._path.stat()
            except OSError:
                if self._snapshot is None:
                    raise
                logger.exception("route table unreadable, keeping previous: %s", self._path)
                return self._snapshot
            stamp = (stat.st_mtime_ns, stat.st_size)
            if self._snapshot is not None and self._stamp == stamp:
                return self._snapshot
            try:
                snapshot = load_route_table(self._path)
            except Exception:
                if self._snapshot is None:
                    raise
                logger.exception(
                    "route table reload failed, keeping previous: %s",
                    self._path,
                )
                return self._snapshot
            self._snapshot = snapshot
            self._stamp = stamp
            logger.info("route table loaded: %d rules", len(snapshot.rules))
            return snapshot


_route_table = RouteTableCache(RULES_PATH)


def get_route_table() -> RouteTableSnapshot:
    return _route_table.snapshot()


# ---------------------------------------------------------------------------
# Template resolution
# ---------------------------------------------------------------------------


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


def tool_allowed(manifest: SkillManifest | None, tool_id: str) -> bool:
    if manifest is None:
        return False
    return tool_id in manifest.allowed_tools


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
    if not tool_allowed(manifest, action.tool_id):
        logger.warning(
            "tool %s not declared by skill %s allowed_tools",
            action.tool_id,
            ctx.skill_id,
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
