"""Generic remote-MCP tool adapter.

One YAML declaration in ``config/tools/<domain>/`` plus one MCP server endpoint is
enough to expose any remote MCP tool through the deterministic orchestration
chain: rules.yaml ``invoke`` args are resolved by ``runtime.py`` before
``invoke`` runs, ``args_map`` then maps them (or ``{{...}}`` context
templates) onto the remote tool's argument names, and the remote result is
normalized into a prompt-injectable note.
"""

import json
import logging
from collections.abc import Mapping
from typing import Any, cast

from app.capabilities.tools.base import ToolContext, ToolResult
from app.capabilities.tools.remote_mcp.client import (
    RemoteMcpClient,
    RemoteMcpError,
    RemoteMcpPayload,
)
from app.capabilities.tools.remote_mcp.config_schema import (
    RemoteMcpResultSpec,
    RemoteMcpSettings,
)
from app.capabilities.tools.runtime import PLACEHOLDER_PATTERN, resolve_template

logger = logging.getLogger(__name__)


class RemoteMcpTool:
    def __init__(
        self, *, tool_id: str, client: RemoteMcpClient, settings: RemoteMcpSettings
    ) -> None:
        self.tool_id = tool_id
        self.version = "1.0.0"
        self.timeout_seconds = settings.timeout_seconds
        self._client = client
        self._settings = settings

    async def invoke(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> ToolResult:
        mcp_args = self.resolve_arguments(ctx, args)
        try:
            payload = await self._client.call_tool(self._settings.remote_tool, mcp_args)
        except RemoteMcpError as error:
            return ToolResult(
                note=None,
                summary={"code": error.code, "retryable": error.retryable},
                status="failed",
                error_code=error.code,
            )
        note = normalize_note(payload, self._settings.result)
        if note is None:
            return ToolResult(
                note=None,
                summary={"code": "MCP_RESPONSE_INVALID"},
                status="failed",
                error_code="MCP_RESPONSE_INVALID",
            )
        return ToolResult(
            note=note,
            summary={"chars": len(note), "remote_tool": self._settings.remote_tool},
        )

    def resolve_arguments(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> dict[str, object]:
        return resolve_mcp_arguments(
            self._settings.args_map, ctx, args, tool_id=self.tool_id
        )

    async def probe(self) -> dict[str, object]:
        try:
            names = await self._client.list_tool_names()
        except RemoteMcpError as error:
            return {
                "status": "degraded" if error.retryable else "failed",
                "code": error.code,
                "retryable": error.retryable,
            }
        if self._settings.remote_tool not in names:
            return {"status": "degraded", "code": "MCP_TOOL_MISSING"}
        return {"status": "ok"}

    async def aclose(self) -> None:
        await self._client.close()


def resolve_mcp_arguments(
    arg_map: Mapping[str, str],
    ctx: ToolContext,
    args: Mapping[str, object],
    *,
    tool_id: str,
) -> dict[str, object]:
    """Map orchestration args onto remote tool argument names.

    Specs containing ``{{...}}`` are resolved against the tool context;
    plain specs are looked up in ``args`` by name. Shared by the
    ``remote_mcp`` and ``local_mcp`` adapters.
    """
    if not arg_map:
        return dict(args)
    resolved: dict[str, object] = {}
    for remote_name, spec in arg_map.items():
        value = (
            resolve_template(spec, ctx)
            if PLACEHOLDER_PATTERN.search(spec)
            else args.get(spec)
        )
        if value is not None:
            resolved[remote_name] = value
        else:
            logger.warning(
                "mcp tool %s: arg %r resolved to None (spec %r)",
                tool_id,
                remote_name,
                spec,
            )
    return resolved


def normalize_note(payload: RemoteMcpPayload, spec: RemoteMcpResultSpec) -> str | None:
    note: str | None = None
    if spec.mode in ("auto", "structured") and payload.structured is not None:
        rendered = render_structured(payload.structured, spec.text_path)
        if rendered:
            note = rendered
    if note is None and spec.mode in ("auto", "text"):
        note = payload.text.strip() or None
    if note is None:
        return None
    max_chars = spec.max_chars
    if len(note) > max_chars:
        note = note[:max_chars]
    return note


def render_structured(structured: Mapping[str, Any], text_path: str | None) -> str | None:
    if text_path:
        value: object = structured
        for part in text_path.split("."):
            if isinstance(value, Mapping):
                value = cast("Mapping[str, object]", value).get(part)
            elif isinstance(value, list):
                items = cast("list[object]", value)
                if not part.isdigit() or int(part) >= len(items):
                    return None
                value = items[int(part)]
            else:
                return None
        if value is None:
            return None
        if isinstance(value, str):
            return value.strip() or None
        return json.dumps(value, ensure_ascii=False)
    return json.dumps(structured, ensure_ascii=False)
