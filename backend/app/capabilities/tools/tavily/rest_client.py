"""REST client for the web search service.

Calls the provider's search endpoint over HTTPS and normalizes the response
into a compact plain-text note for prompt injection.
"""

import asyncio
import logging
import time
from collections.abc import Callable, Mapping
from typing import Any, cast

import httpx

from app.capabilities.tools.tavily.client import (
    TavilySearchItem,
    TavilyUnavailableError,
    format_search_note,
)

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = frozenset({408, 425, 429, 500, 502, 503, 504})
DEFAULT_SEARCH_PATH = "/search"
DEFAULT_MAX_RESULTS = 5
DEFAULT_MAX_ANSWER_CHARS = 4000


class _RetryableSearchError(Exception):
    def __init__(self, *, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class HttpTavilyClient:
    def __init__(
        self,
        *,
        endpoint: str,
        api_key: str,
        search_depth: str = "basic",
        max_results: int = DEFAULT_MAX_RESULTS,
        include_answer: bool = True,
        connect_timeout: float = 10.0,
        read_timeout: float = 20.0,
        max_retries: int = 1,
        retry_base_delay: float = 0.2,
        max_answer_chars: int = DEFAULT_MAX_ANSWER_CHARS,
        clock: Callable[[], float] = time.monotonic,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self._api_key = api_key
        self.search_depth = search_depth
        self.max_results = max_results
        self._include_answer = include_answer
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._max_answer_chars = max_answer_chars
        self._clock = clock
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(
                connect=connect_timeout,
                read=read_timeout,
                write=10.0,
                pool=5.0,
            ),
        )

    async def search(self, query: str, request_id: str | None = None) -> str:
        started = self._clock()
        attempts = 0
        last_error: _RetryableSearchError | None = None
        for attempt in range(self._max_retries + 1):
            attempts = attempt + 1
            try:
                return await self._post_search(query, request_id)
            except _RetryableSearchError as error:
                last_error = error
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_base_delay * (2**attempt))
        assert last_error is not None
        raise TavilyUnavailableError(
            code=last_error.code,
            message=last_error.message,
            retryable=True,
            attempts=attempts,
            duration_ms=int((self._clock() - started) * 1000),
        ) from last_error

    async def _post_search(self, query: str, request_id: str | None) -> str:
        body: dict[str, object] = {
            "api_key": self._api_key,
            "query": query,
            "search_depth": self.search_depth,
            "max_results": self.max_results,
            "include_answer": self._include_answer,
        }
        headers = {"User-Agent": "zai-chat-tavily-client/1.0"}
        if request_id:
            headers["X-Request-Id"] = request_id
        try:
            response = await self._client.post(
                f"{self.endpoint}{DEFAULT_SEARCH_PATH}",
                json=body,
                headers=headers,
            )
        except httpx.HTTPError as error:
            raise _RetryableSearchError(
                code="SEARCH_UNAVAILABLE",
                message="搜索服务暂时不可用",
            ) from error
        if response.status_code in RETRYABLE_STATUS_CODES:
            raise _RetryableSearchError(
                code="SEARCH_UNAVAILABLE",
                message=f"搜索服务返回 {response.status_code}",
            )
        if response.status_code != 200:
            raise TavilyUnavailableError(
                code="SEARCH_REQUEST_REJECTED",
                message=f"搜索服务拒绝请求（{response.status_code}）",
                retryable=False,
                provider_status=response.status_code,
            )
        try:
            data = cast("Mapping[str, Any]", response.json())
        except ValueError as error:
            raise TavilyUnavailableError(
                code="SEARCH_BAD_RESPONSE",
                message="搜索服务返回了无法解析的响应",
                retryable=False,
                provider_status=response.status_code,
            ) from error
        return self._format(data)

    def _format(self, data: Mapping[str, Any]) -> str:
        answer = data.get("answer")
        raw_results = data.get("results")
        items: list[TavilySearchItem] = []
        if isinstance(raw_results, list):
            for entry in cast("list[object]", raw_results):
                if not isinstance(entry, dict):
                    continue
                item_map = cast("dict[str, Any]", entry)
                url = item_map.get("url")
                if not isinstance(url, str) or not url:
                    continue
                score = item_map.get("score")
                items.append(
                    TavilySearchItem(
                        title=str(item_map.get("title") or ""),
                        url=url,
                        content=str(item_map.get("content") or ""),
                        score=float(score) if isinstance(score, (int, float)) else None,
                    )
                )
        return format_search_note(
            answer=answer if isinstance(answer, str) else "",
            items=items,
            max_chars=self._max_answer_chars,
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()
