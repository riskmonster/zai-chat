"""``kind: local_mcp`` tool adapter.

Resolves ``<module>.<tool>`` tool ids against the ``McpModuleRegistry`` and
invokes the remote tool in-process. Mirrors :class:`RemoteMcpTool` — same
argument mapping, note normalization and error codes — so orchestration,
SSE events and prompt injection cannot tell the transport apart.
"""

import logging
from collections.abc import Mapping
from typing import cast

from app.capabilities.tools.base import ToolContext, ToolResult
from app.capabilities.tools.local_mcp.client import LocalMcpClient
from app.capabilities.tools.local_mcp.config_schema import LocalMcpSettings
from app.capabilities.tools.remote_mcp.client import RemoteMcpError
from app.capabilities.tools.remote_mcp.tool import (
    normalize_note,
    resolve_mcp_arguments,
)

logger = logging.getLogger(__name__)


class LocalMcpTool:
    def __init__(
        self,
        *,
        tool_id: str,
        remote_tool: str,
        client: LocalMcpClient,
        settings: LocalMcpSettings,
    ) -> None:
        self.tool_id = tool_id
        self.remote_tool = remote_tool
        self.version = "1.0.0"
        self.timeout_seconds = settings.timeout_seconds
        self._client = client
        self._settings = settings

    async def invoke(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> ToolResult:
        mcp_args = resolve_mcp_arguments(
            self._settings.args_map, ctx, args, tool_id=self.tool_id
        )
        try:
            payload = await self._client.call_tool(self.remote_tool, mcp_args)
        except RemoteMcpError as error:
            return ToolResult(
                note=None,
                summary={"code": error.code, "retryable": error.retryable},
                status="failed",
                error_code=error.code,
            )
        note: str | None
        param_updates: dict[str, object] | None = None
        structured = (
            payload.structured if isinstance(payload.structured, Mapping) else None
        )
        note_field = structured.get("note") if structured is not None else None
        if isinstance(note_field, str):
            # Convention: structured payloads may carry a dedicated ``note``
            # field for prompt injection plus ``param_updates`` suggestions.
            candidate = note_field.strip()
            note = (
                candidate[: self._settings.result.max_chars]
                if candidate
                else None
            )
            raw_updates = structured.get("param_updates") if structured else None
            if isinstance(raw_updates, Mapping):
                param_updates = {
                    str(key): value
                    for key, value in cast(
                        "Mapping[object, object]", raw_updates
                    ).items()
                }
        else:
            note = normalize_note(payload, self._settings.result)
        if note is None:
            return ToolResult(
                note=None,
                summary={"code": "MCP_RESPONSE_INVALID"},
                status="failed",
                error_code="MCP_RESPONSE_INVALID",
            )
        summary: dict[str, object] = {
            "chars": len(note),
            "remote_tool": self.remote_tool,
        }
        if param_updates:
            summary["param_updates"] = param_updates
        return ToolResult(note=note, summary=summary)

    async def probe(self) -> dict[str, object]:
        try:
            names = await self._client.list_tool_names()
        except RemoteMcpError as error:
            return {
                "status": "degraded" if error.retryable else "failed",
                "code": error.code,
                "retryable": error.retryable,
            }
        if self.remote_tool not in names:
            return {"status": "degraded", "code": "MCP_TOOL_MISSING"}
        return {"status": "ok"}

    async def aclose(self) -> None:
        await self._client.aclose()
