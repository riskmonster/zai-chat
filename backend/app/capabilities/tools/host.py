"""Process-level tool host.

Owns shared downstream clients for every enabled tool declared in
``config/tools/**/*.yaml``. Generation runs obtain a lightweight
:class:`ToolRegistry` per execution; clients live for the process lifetime.
"""

import logging
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, cast

from app.capabilities.tools.base import Tool
from app.capabilities.tools.context7 import Context7Tool
from app.capabilities.tools.context7.factory import create_context7_client
from app.capabilities.tools.design import DesignReferenceTool
from app.capabilities.tools.design.factory import create_design_client
from app.capabilities.tools.literature.factories import (
    create_cinii_tool,
    create_jstage_tool,
)
from app.capabilities.tools.registry import ToolConfig, get_tool_configs
from app.capabilities.tools.remote_mcp import REMOTE_MCP_KIND, create_remote_mcp_tool
from app.capabilities.tools.runtime import ToolRegistry
from app.capabilities.tools.tavily import TavilySearchTool
from app.capabilities.tools.tavily.factory import create_tavily_client
from app.capabilities.tools.web import WebSearchTool
from app.capabilities.tools.web.factory import create_web_search_client
from app.core.config import Settings

logger = logging.getLogger(__name__)

ToolFactory = Callable[[Settings, "ToolConfig | None"], Tool]


@dataclass(frozen=True, slots=True)
class ToolProbeResult:
    tool_id: str
    status: str
    code: str | None = None
    retryable: bool | None = None
    duration_ms: int | None = None


def _remote_mcp_tool_factory(_settings: Settings, config: ToolConfig | None) -> Tool:
    if config is None:
        raise ValueError("remote_mcp tool requires a tool config")
    return create_remote_mcp_tool(config)


def default_tool_factories() -> dict[str, ToolFactory]:
    return {
        "context7.query_docs": lambda settings, config: Context7Tool(
            create_context7_client(settings, config)
        ),
        "design.search_reference": lambda _settings, config: DesignReferenceTool(
            create_design_client(config)
        ),
        "tavily.search_web": lambda _settings, config: TavilySearchTool(
            create_tavily_client(config)
        ),
        "web.search": lambda _settings, config: WebSearchTool(create_web_search_client(config)),
        "literature.search_jstage": lambda _settings, config: create_jstage_tool(config),
        "literature.search_cinii": lambda _settings, config: create_cinii_tool(config),
    }


class ToolHost:
    def __init__(
        self,
        settings: Settings,
        *,
        factories: Mapping[str, ToolFactory] | None = None,
    ) -> None:
        self._settings = settings
        self._factories = dict(factories) if factories is not None else default_tool_factories()
        self._tools: dict[str, Tool] = {}
        self._closed = False

    def _enabled_configs(self) -> dict[str, ToolConfig]:
        return {config.tool_id: config for config in get_tool_configs() if config.enabled}

    def _ensure_tool(self, tool_id: str) -> Tool | None:
        tool = self._tools.get(tool_id)
        if tool is not None:
            return tool
        factory = self._factories.get(tool_id)
        config = self._enabled_configs().get(tool_id)
        if factory is None and config is not None and config.values.get("kind") == REMOTE_MCP_KIND:
            factory = _remote_mcp_tool_factory

        if factory is None or config is None:
            return None
        try:
            tool = factory(self._settings, config)
        except Exception:
            logger.exception("tool client construction failed: %s", tool_id)
            return None
        self._tools[tool_id] = tool
        return tool

    def registry(self) -> ToolRegistry:
        tool_ids = set(self._factories)
        for config in self._enabled_configs().values():
            if config.values.get("kind") == REMOTE_MCP_KIND:
                tool_ids.add(config.tool_id)
        tools: list[Tool] = []
        for tool_id in tool_ids:
            if tool_id not in self._enabled_configs():
                continue
            tool = self._ensure_tool(tool_id)
            if tool is not None:
                tools.append(tool)
        return ToolRegistry(tools)

    async def probe(self, tool_id: str) -> ToolProbeResult:
        tool = self._ensure_tool(tool_id)
        if tool is None:
            return ToolProbeResult(tool_id=tool_id, status="unconfigured")
        probe = getattr(tool, "probe", None)
        if not callable(probe):
            return ToolProbeResult(tool_id=tool_id, status="unknown")
        try:
            result: dict[str, Any] = await cast("Callable[[], Awaitable[dict[str, Any]]]", probe)()
        except Exception:
            logger.exception("tool probe failed: %s", tool_id)
            return ToolProbeResult(tool_id=tool_id, status="failed", code="PROBE_ERROR")
        return ToolProbeResult(
            tool_id=tool_id,
            status=str(result.get("status", "unknown")),
            code=result.get("code") if isinstance(result.get("code"), str) else None,
            retryable=(
                result.get("retryable") if isinstance(result.get("retryable"), bool) else None
            ),
        )

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        for tool_id, tool in self._tools.items():
            try:
                await tool.aclose()
            except Exception:
                logger.exception("tool close failed: %s", tool_id)
        self._tools.clear()
