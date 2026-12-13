"""Default web search tool.

Exposes a single ``web.search`` capability backed by an ordered provider
chain (keyed providers first, keyless fallback). Routing rules only see
``web.search``; provider selection lives in the factory.
"""

from collections.abc import Mapping

from app.capabilities.tools.base import ToolContext, ToolResult
from app.capabilities.tools.tavily.client import TavilyUnavailableError
from app.capabilities.tools.web.client import SearchClient

WEB_SEARCH_TOOL_ID = "web.search"


class WebSearchTool:
    tool_id = WEB_SEARCH_TOOL_ID
    version = "1.0.0"
    timeout_seconds = 60.0

    def __init__(self, client: SearchClient) -> None:
        self._client = client

    async def invoke(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> ToolResult:
        query = args.get("query")
        question = query if isinstance(query, str) and query.strip() else ctx.question
        try:
            answer = await self._client.search(question, ctx.request_id)
        except TavilyUnavailableError as error:
            return ToolResult(
                note=None,
                summary={"code": error.code},
                status="failed",
                error_code=error.code,
            )
        return ToolResult(
            note=answer,
            summary={"chars": len(answer)},
        )

    async def probe(self) -> dict[str, object]:
        try:
            await self._client.search("python official documentation", "probe")
        except TavilyUnavailableError as error:
            return {
                "status": "degraded" if error.retryable else "failed",
                "code": error.code,
                "retryable": error.retryable,
            }
        return {"status": "ok"}

    async def aclose(self) -> None:
        await self._client.close()
