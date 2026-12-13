"""Design reference lookup client contracts.

The client wraps a remote MCP endpoint that exposes a ``find`` tool returning
UI/design references. All persistence, SSE events, timeouts and failure
degradation are owned by ``tools/runtime.py``.
"""

from collections.abc import Sequence
from typing import Protocol

from mcp.types import TextContent


class DesignUnavailableError(Exception):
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


class DesignReferenceClient(Protocol):
    async def search(self, query: str, request_id: str | None = None) -> str: ...

    async def close(self) -> None: ...


def extract_text(content: Sequence[object]) -> str:
    parts: list[str] = []
    for item in content:
        if isinstance(item, TextContent) and item.text.strip():
            parts.append(item.text.strip())
    return "\n\n".join(parts)
