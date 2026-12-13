"""Unified web search client contracts.

``web.search`` is the default search capability: an ordered chain of
providers (keyed first, keyless fallback) behind one :class:`Tool` so
routing rules stay provider-agnostic. All persistence, SSE events,
timeouts and failure degradation are owned by ``tools/runtime.py``.
"""

import logging
from collections.abc import Sequence

from app.capabilities.tools.tavily.client import (
    TavilySearchClient,
    TavilySearchItem,
    TavilyUnavailableError,
    format_search_note,
)

logger = logging.getLogger(__name__)

SearchClient = TavilySearchClient


class SearchProviderError(TavilyUnavailableError):
    """Provider failure carrying which backend produced it."""

    def __init__(self, provider: str, error: TavilyUnavailableError) -> None:
        super().__init__(
            code=error.code,
            message=error.message,
            retryable=error.retryable,
            provider_status=error.provider_status,
            attempts=error.attempts,
            duration_ms=error.duration_ms,
        )
        self.provider = provider


class ChainSearchClient:
    """Try providers in order; first successful note wins."""

    def __init__(self, providers: Sequence[tuple[str, SearchClient]]) -> None:
        self.providers = tuple(providers)

    async def search(self, query: str, request_id: str | None = None) -> str:
        last_error: TavilyUnavailableError | None = None
        for name, client in self.providers:
            try:
                return await client.search(query, request_id)
            except TavilyUnavailableError as error:
                last_error = error
                logger.info("search provider %s failed, trying next: %s", name, error.code)
        if last_error is not None:
            raise last_error
        raise TavilyUnavailableError(
            code="SEARCH_NO_PROVIDER",
            message="没有可用的搜索服务",
            retryable=False,
        )

    async def close(self) -> None:
        for _, client in self.providers:
            try:
                await client.close()
            except Exception:
                logger.exception("search provider close failed")


def format_keyless_note(
    items: Sequence[dict[str, object]],
    *,
    max_chars: int,
) -> str:
    converted = [
        TavilySearchItem(
            title=str(item.get("title") or ""),
            url=str(item.get("href") or item.get("url") or ""),
            content=str(item.get("body") or item.get("content") or ""),
        )
        for item in items
        if str(item.get("href") or item.get("url") or "")
    ]
    return format_search_note(answer="", items=converted, max_chars=max_chars)
