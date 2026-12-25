"""In-process MCP client: calls module tools over ``InMemoryTransport``.

Wraps :class:`RemoteMcpClient` with a memory transport bound to the module's
``MCPServer`` instance, so protocol semantics (initialize → call → close,
error mapping, payload normalization) are identical to the remote channel —
only the transport differs. Each call opens a short-lived session, matching
the per-invoke strategy of the HTTP client.
"""

from collections.abc import Mapping

from mcp.client._memory import InMemoryTransport
from mcp.server.mcpserver import MCPServer

from app.capabilities.tools.remote_mcp.client import (
    RemoteMcpClient,
    RemoteMcpPayload,
)


class LocalMcpClient:
    def __init__(
        self,
        *,
        module: str,
        server: MCPServer,
        max_retries: int = 0,
    ) -> None:
        self._client = RemoteMcpClient(
            endpoint=f"memory://{module}",
            max_retries=max_retries,
            transport_factory=lambda: InMemoryTransport(server),
        )

    async def call_tool(
        self,
        name: str,
        arguments: Mapping[str, object],
    ) -> RemoteMcpPayload:
        return await self._client.call_tool(name, arguments)

    async def list_tool_names(self) -> frozenset[str]:
        return await self._client.list_tool_names()

    async def aclose(self) -> None:
        await self._client.close()
