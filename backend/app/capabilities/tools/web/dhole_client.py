"""dhole-mcp provider leg for the ``web.search`` chain.

Wraps the generic ``remote_mcp`` client around the dhole sidecar's
``web_search`` tool so the chain can fall through tavily → dhole → ddgs
with one ``SearchClient`` contract. Configuration is shared with the
``dhole.web_search`` tool declaration in ``config/tools/search/dhole.yaml``.
"""

from app.capabilities.tools.registry import ToolConfig
from app.capabilities.tools.remote_mcp.client import RemoteMcpClient, RemoteMcpError
from app.capabilities.tools.remote_mcp.config_schema import (
    RemoteMcpSettings,
    parse_remote_mcp_settings,
)
from app.capabilities.tools.remote_mcp.tool import normalize_note
from app.capabilities.tools.tavily.client import TavilyUnavailableError

DHOLE_TOOL_ID = "dhole.web_search"


class DholeMcpSearchClient:
    def __init__(self, *, client: RemoteMcpClient, settings: RemoteMcpSettings) -> None:
        self._client = client
        self._settings = settings

    async def search(self, query: str, request_id: str | None = None) -> str:
        try:
            payload = await self._client.call_tool(
                self._settings.remote_tool, {"query": query}
            )
        except RemoteMcpError as error:
            raise TavilyUnavailableError(
                code=error.code,
                message=error.message,
                retryable=error.retryable,
                provider_status=error.provider_status,
            ) from error
        note = normalize_note(payload, self._settings.result)
        if note is None:
            raise TavilyUnavailableError(
                code="SEARCH_EMPTY",
                message="搜索服务未返回结果",
                retryable=True,
            )
        return note

    async def close(self) -> None:
        await self._client.close()


def create_dhole_search_client(config: ToolConfig) -> DholeMcpSearchClient:
    settings = parse_remote_mcp_settings(dict(config.values), source=config.tool_id)
    client = RemoteMcpClient(
        endpoint=settings.endpoint,
        headers=settings.auth.headers(),
        connect_timeout=settings.connect_timeout,
        read_timeout=settings.read_timeout,
        max_retries=settings.max_retries,
        retry_base_delay=settings.retry_base_delay,
    )
    return DholeMcpSearchClient(client=client, settings=settings)
