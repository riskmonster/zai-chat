"""Web search client contracts.

The client wraps a remote search endpoint and normalizes results into a
compact plain-text note for prompt injection. All persistence, SSE events,
timeouts and failure degradation are owned by ``tools/runtime.py``.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


class TavilyUnavailableError(Exception):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        retryable: bool,
        provider_status: int | None = None,
        attempts: int = 0,
        duration_ms: int = 0,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.provider_status = provider_status
        self.attempts = attempts
        self.duration_ms = duration_ms


@dataclass(frozen=True, slots=True)
class TavilySearchItem:
    title: str
    url: str
    content: str
    score: float | None = None


class TavilySearchClient(Protocol):
    async def search(self, query: str, request_id: str | None = None) -> str: ...

    async def close(self) -> None: ...


def format_search_note(
    *,
    answer: str,
    items: Sequence[TavilySearchItem],
    max_chars: int,
) -> str:
    sections: list[str] = []
    if answer.strip():
        sections.append(f"直接回答：{answer.strip()}")
    for index, item in enumerate(items, start=1):
        title = item.title.strip() or item.url
        snippet = item.content.strip()
        sections.append(f"{index}. {title}\n   {item.url}\n   {snippet}")
    note = "\n\n".join(sections)
    if len(note) > max_chars:
        note = note[:max_chars].rstrip() + "…"
    return note
