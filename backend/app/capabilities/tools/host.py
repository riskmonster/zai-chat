"""Process-level tool host.

Owns shared downstream clients for every enabled tool declared in
``config/tools/**/*.yaml``. Generation runs obtain a lightweight
:class:`ToolRegistry` per execution; clients live for the process lifetime.
"""

import logging
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from app.capabilities.tools.base import Tool
from app.capabilities.tools.context7 import Context7Tool
from app.capabilities.tools.context7.factory import create_context7_client
from app.capabilities.tools.design import DesignReferenceTool
from app.capabilities.tools.design.factory import create_design_client
from app.capabilities.tools.literature.factories import (
    create_cinii_tool,
    create_jstage_tool,
)
from app.capabilities.tools.local_mcp.config_schema import LOCAL_MCP_KIND
from app.capabilities.tools.registry import ToolConfig, get_tool_configs
from app.capabilities.tools.remote_mcp import REMOTE_MCP_KIND, create_remote_mcp_tool
from app.capabilities.tools.runtime import ToolRegistry
from app.capabilities.tools.tavily import TavilySearchTool
from app.capabilities.tools.tavily.factory import create_tavily_client
from app.capabilities.tools.web import WebSearchTool
from app.capabilities.tools.web.factory import create_web_search_client
from app.core.config import Settings

if TYPE_CHECKING:
    from app.capabilities.mcp_modules import McpModuleRegistry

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
        mcp_registry: "McpModuleRegistry | None" = None,
    ) -> None:
        self._settings = settings
        self._factories = dict(factories) if factories is not None else default_tool_factories()
        self._mcp_registry_override = mcp_registry
        self._mcp: McpModuleRegistry | None = None
        self._tools: dict[str, Tool] = {}
        self._closed = False

    def _mcp_registry(self) -> "McpModuleRegistry":
        if self._mcp_registry_override is not None:
            return self._mcp_registry_override
        if self._mcp is None:
            from app.capabilities.mcp_modules import get_mcp_registry

            self._mcp = get_mcp_registry()
        return self._mcp

    def _is_auto_mcp_tool(self, tool_id: str) -> bool:
        """True when ``tool_id`` is ``<module>.<tool>`` in the loaded manifest."""
        module_name, sep, remote_tool = tool_id.partition(".")
        if not sep:
            return False
        return self._mcp_registry().has_tool(module_name, remote_tool)

    def _build_local_mcp_tool(
        self, tool_id: str, config: ToolConfig | None
    ) -> Tool | None:
        from app.capabilities.tools.local_mcp import create_local_mcp_tool

        try:
            values = dict(config.values) if config is not None else {}
            tool = create_local_mcp_tool(
                tool_id=tool_id,
                values=values,
                registry=self._mcp_registry(),
            )
        except Exception:
            logger.exception("local_mcp tool construction failed: %s", tool_id)
            return None
        self._tools[tool_id] = tool
        return tool

    @staticmethod
    def _config_map() -> dict[str, ToolConfig]:
        return {config.tool_id: config for config in get_tool_configs()}

    def _ensure_tool(self, tool_id: str) -> Tool | None:
        tool = self._tools.get(tool_id)
        if tool is not None:
            return tool
        config = self._config_map().get(tool_id)
        if config is not None and not config.enabled:
            return None
        factory = self._factories.get(tool_id)
        if factory is not None:
            if config is None:
                return None
        elif config is not None and config.values.get("kind") == REMOTE_MCP_KIND:
            factory = _remote_mcp_tool_factory
        elif (config is not None and config.values.get("kind") == LOCAL_MCP_KIND) or (
            config is None and self._is_auto_mcp_tool(tool_id)
        ):
            return self._build_local_mcp_tool(tool_id, config)
        else:
            return None

        try:
            tool = factory(self._settings, config)
        except Exception:
            logger.exception("tool client construction failed: %s", tool_id)
            return None
        self._tools[tool_id] = tool
        return tool

    def registry(self) -> ToolRegistry:
        configs = self._config_map()
        tool_ids = set(self._factories)
        for tool_id, config in configs.items():
            if not config.enabled:
                continue
            if config.values.get("kind") in (REMOTE_MCP_KIND, LOCAL_MCP_KIND):
                tool_ids.add(tool_id)
        # Auto-register every tool exposed by the MCP module manifests; YAML
        # is only an optional override (disable / args_map / budgets).
        for entry in self._mcp_registry().entries():
            for remote_name in entry.tools:
                tool_id = f"{entry.name}.{remote_name}"
                config = configs.get(tool_id)
                if config is not None and not config.enabled:
                    continue
                tool_ids.add(tool_id)
        tools: list[Tool] = []
        for tool_id in tool_ids:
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
