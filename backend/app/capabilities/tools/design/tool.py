"""Design reference lookup tool.

Wraps the design reference MCP client behind the generic :class:`Tool`
protocol. All persistence, SSE events, timeouts and failure degradation are
owned by ``tools/runtime.py``.
"""

from collections.abc import Mapping

from app.capabilities.tools.base import ToolContext, ToolResult
from app.capabilities.tools.design.client import (
    DesignReferenceClient,
    DesignUnavailableError,
)

DESIGN_SEARCH_TOOL_ID = "design.search_reference"


class DesignReferenceTool:
    tool_id = DESIGN_SEARCH_TOOL_ID
    version = "1.0.0"
    timeout_seconds = 45.0

    def __init__(self, client: DesignReferenceClient) -> None:
        self._client = client

    async def invoke(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> ToolResult:
        query = args.get("query")
        topic = args.get("topic")
        question = (
            topic
            if isinstance(topic, str) and topic.strip()
            else query
            if isinstance(query, str) and query.strip()
            else ctx.question
        )
        try:
            references = await self._client.search(question, ctx.request_id)
        except DesignUnavailableError as error:
            return ToolResult(
                note=None,
                summary={"code": error.code},
                status="failed",
                error_code=error.code,
            )
        return ToolResult(
            note=references,
            summary={"chars": len(references)},
        )

    async def probe(self) -> dict[str, object]:
        try:
            await self._client.search("landing page hero", "probe")
        except DesignUnavailableError as error:
            return {
                "status": "degraded" if error.retryable else "failed",
                "code": error.code,
                "retryable": error.retryable,
            }
        return {"status": "ok"}

    async def aclose(self) -> None:
        await self._client.close()
