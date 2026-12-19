"""Factory for ``kind: remote_mcp`` tool declarations.

Builds a :class:`RemoteMcpClient` + :class:`RemoteMcpTool` pair from a
validated :class:`ToolConfig`. Kept separate from ``host.py`` so the generic
adapter never leaks into the native tool factories.
"""

from app.capabilities.tools.registry import ToolConfig
from app.capabilities.tools.remote_mcp.client import RemoteMcpClient
from app.capabilities.tools.remote_mcp.config_schema import parse_remote_mcp_settings
from app.capabilities.tools.remote_mcp.tool import RemoteMcpTool


def create_remote_mcp_tool(config: ToolConfig) -> RemoteMcpTool:
    settings = parse_remote_mcp_settings(dict(config.values), source=config.tool_id)
    client = RemoteMcpClient(
        endpoint=settings.endpoint,
        headers=settings.auth.headers(),
        connect_timeout=settings.connect_timeout,
        read_timeout=settings.read_timeout,
        max_retries=settings.max_retries,
        retry_base_delay=settings.retry_base_delay,
    )
    return RemoteMcpTool(tool_id=config.tool_id, client=client, settings=settings)
