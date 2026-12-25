"""Factory for ``kind: local_mcp`` tools (explicit YAML or auto-registered).

The ``tool_id`` namespace ``<module>.<tool>`` is resolved against the
:class:`McpModuleRegistry`; the remote tool name is everything after the
first dot. Auto-registered tools pass an empty ``values`` mapping and get
default settings — YAML only appears when an override is needed.
"""

from collections.abc import Mapping

from app.capabilities.mcp_modules import McpModuleRegistry
from app.capabilities.tools.local_mcp.client import LocalMcpClient
from app.capabilities.tools.local_mcp.config_schema import (
    LOCAL_MCP_KIND,
    LocalMcpConfigError,
    LocalMcpSettings,
    parse_local_mcp_settings,
)
from app.capabilities.tools.local_mcp.tool import LocalMcpTool


def split_tool_id(tool_id: str) -> tuple[str, str]:
    module, sep, remote_tool = tool_id.partition(".")
    if not sep or not module or not remote_tool:
        raise LocalMcpConfigError(
            f"{tool_id}: local_mcp tool_id must be '<module>.<tool>'"
        )
    return module, remote_tool


def create_local_mcp_tool(
    *,
    tool_id: str,
    values: Mapping[str, object],
    registry: McpModuleRegistry,
) -> LocalMcpTool:
    module_name, remote_tool = split_tool_id(tool_id)
    entry = registry.get(module_name)
    if entry is None:
        raise LocalMcpConfigError(
            f"{tool_id}: unknown mcp module {module_name!r}"
        )
    if not registry.loaded:
        raise LocalMcpConfigError(
            f"{tool_id}: mcp module registry manifests not loaded; "
            "call ensure_mcp_modules() at startup"
        )
    if remote_tool not in entry.tools:
        raise LocalMcpConfigError(
            f"{tool_id}: mcp module {module_name!r} has no tool {remote_tool!r}"
        )
    settings = parse_local_mcp_settings(dict(values), source=tool_id)
    client = LocalMcpClient(module=module_name, server=entry.mcp)
    return LocalMcpTool(
        tool_id=tool_id,
        remote_tool=remote_tool,
        client=client,
        settings=settings,
    )


__all__ = [
    "LOCAL_MCP_KIND",
    "LocalMcpConfigError",
    "LocalMcpSettings",
    "create_local_mcp_tool",
    "parse_local_mcp_settings",
    "split_tool_id",
]
