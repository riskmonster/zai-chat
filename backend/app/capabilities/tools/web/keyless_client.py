"""Keyless web search client backed by the ``ddgs`` metasearch library.

The library aggregates public search engines without credentials; engine
availability varies by network region, so failures surface as
``TavilyUnavailableError`` and the chain client can fall through.
"""

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Any, Protocol

from app.capabilities.tools.tavily.client import TavilyUnavailableError
from app.capabilities.tools.web.client import format_keyless_note

logger = logging.getLogger(__name__)

DEFAULT_MAX_RESULTS = 5
DEFAULT_TIMEOUT_SECONDS = 20.0


class _DdgsBackend(Protocol):
    def text(self, query: str, **kwargs: Any) -> list[dict[str, Any]]: ...

    def __enter__(self) -> "_DdgsBackend": ...

    def __exit__(self, *args: object) -> None: ...


class DdgsSearchClient:
    def __init__(
        self,
        *,
        backend: str = "auto",
        region: str | None = None,
        safesearch: str | None = None,
        max_results: int = DEFAULT_MAX_RESULTS,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        max_answer_chars: int = 4000,
        clock: Callable[[], float] = time.monotonic,
        ddgs_factory: Callable[[], _DdgsBackend] | None = None,
    ) -> None:
        self.backend = backend
        self.max_results = max_results
        self._region = region
        self._safesearch = safesearch
        self._timeout_seconds = timeout_seconds
        self._max_answer_chars = max_answer_chars
        self._clock = clock
        self._ddgs_factory = ddgs_factory or _default_ddgs_factory

    async def search(self, query: str, request_id: str | None = None) -> str:
        started = self._clock()
        try:
            items = await asyncio.wait_for(
                asyncio.to_thread(self._run_search, query),
                timeout=self._timeout_seconds,
            )
        except TimeoutError as error:
            raise TavilyUnavailableError(
                code="SEARCH_TIMEOUT",
                message="搜索服务响应超时",
                retryable=True,
                duration_ms=int((self._clock() - started) * 1000),
            ) from error
        except TavilyUnavailableError:
            raise
        except Exception as error:
            logger.info("keyless search failed: %s", error)
            raise TavilyUnavailableError(
                code="SEARCH_UNAVAILABLE",
                message="免密搜索服务暂时不可用",
                retryable=True,
                duration_ms=int((self._clock() - started) * 1000),
            ) from error
        if not items:
            raise TavilyUnavailableError(
                code="SEARCH_EMPTY",
                message="搜索服务未返回结果",
                retryable=True,
                duration_ms=int((self._clock() - started) * 1000),
            )
        return format_keyless_note(items, max_chars=self._max_answer_chars)

    def _run_search(self, query: str) -> list[dict[str, Any]]:
        kwargs: dict[str, Any] = {
            "max_results": self.max_results,
            "backend": self.backend,
        }
        if self._region:
            kwargs["region"] = self._region
        if self._safesearch:
            kwargs["safesearch"] = self._safesearch
        with self._ddgs_factory() as ddgs:
            results = ddgs.text(query, **kwargs)
        return list(results)

    async def close(self) -> None:
        return


def _default_ddgs_factory() -> _DdgsBackend:
    from ddgs import DDGS  # pyright: ignore[reportMissingImports, reportUnknownVariableType]

    return DDGS()
