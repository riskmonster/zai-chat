"""Context7 documentation lookup tool.

Wraps the ``tools/context7`` MCP client behind the generic
:class:`Tool` protocol. All persistence, SSE events, timeouts and failure
degradation are owned by ``tools/runtime.py``.
"""

from collections.abc import Mapping

from app.capabilities.tools.base import ToolContext, ToolResult
from app.capabilities.tools.context7.client import Context7Client, Context7UnavailableError

CONTEXT7_QUERY_TOOL_ID = "context7.query_docs"


class Context7Tool:
    tool_id = CONTEXT7_QUERY_TOOL_ID
    version = "1.0.0"
    timeout_seconds = 60.0

    def __init__(self, client: Context7Client) -> None:
        self._client = client

    async def invoke(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> ToolResult:
        query = args.get("query")
        question = query if isinstance(query, str) and query else ctx.question
        try:
            answer = await self._client.answer(question, ctx.request_id)
        except Context7UnavailableError as error:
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
            await self._client.answer("React useEffect", "probe", bypass_cache=True)
        except Context7UnavailableError as error:
            return {
                "status": "degraded" if error.retryable else "failed",
                "code": error.code,
                "retryable": error.retryable,
            }
        return {"status": "ok"}

    async def aclose(self) -> None:
        await self._client.close()
