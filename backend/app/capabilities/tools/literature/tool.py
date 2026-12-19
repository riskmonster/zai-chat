"""Generic literature search tool: one Tool impl over any provider client."""

from collections.abc import Mapping

from app.capabilities.tools.base import ToolContext, ToolResult
from app.capabilities.tools.literature.types import (
    LiteratureSearchClient,
    LiteratureSearchError,
    format_literature_note,
)

DEFAULT_MAX_CHARS = 6000


class LiteratureSearchTool:
    def __init__(
        self,
        *,
        tool_id: str,
        source_label: str,
        client: LiteratureSearchClient,
        timeout_seconds: float = 45.0,
        max_chars: int = DEFAULT_MAX_CHARS,
    ) -> None:
        self.tool_id = tool_id
        self.version = "1.0.0"
        self.timeout_seconds = timeout_seconds
        self._source_label = source_label
        self._client = client
        self._max_chars = max_chars

    async def invoke(
        self,
        ctx: ToolContext,
        args: Mapping[str, object],
    ) -> ToolResult:
        query_arg = args.get("query")
        query = (
            query_arg.strip()
            if isinstance(query_arg, str) and query_arg.strip()
            else ctx.question.strip()
        )
        count_arg = args.get("count")
        count = count_arg if isinstance(count_arg, int) and 1 <= count_arg <= 50 else 10
        try:
            result = await self._client.search(
                query, count=count, request_id=ctx.request_id
            )
        except LiteratureSearchError as error:
            return ToolResult(
                note=None,
                summary={"code": error.code, "retryable": error.retryable},
                status="failed",
                error_code=error.code,
            )
        note = format_literature_note(
            source_label=self._source_label,
            result=result,
            max_chars=self._max_chars,
        )
        return ToolResult(
            note=note,
            summary={"hits": len(result.hits), "total": result.total},
        )

    async def probe(self) -> dict[str, object]:
        try:
            await self._client.search("医学", count=1, request_id="probe")
        except LiteratureSearchError as error:
            return {
                "status": "degraded" if error.retryable else "failed",
                "code": error.code,
                "retryable": error.retryable,
            }
        return {"status": "ok"}

    async def aclose(self) -> None:
        await self._client.close()
