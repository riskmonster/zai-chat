import re
import secrets
import time
from collections.abc import Callable, Sequence

import httpx2
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent
from tenacity import AsyncRetrying, RetryCallState, retry_if_exception_type, stop_after_attempt

from app.capabilities.tools.context7.client import (
    Context7UnavailableError,
    no_match_answer,
    normalize_answer,
)
from app.capabilities.tools.context7.types import Context7DocsResult, LibraryResolution
from app.core.config import Settings, get_settings

LIBRARY_ID_PATTERN = re.compile(r"Context7-compatible library ID:\s*(/\S+)")


class _RetryableContext7Error(Exception):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        provider_status: int | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.provider_status = provider_status
        self.retry_after = retry_after


class McpContext7Client:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: httpx2.AsyncClient | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings if settings is not None else get_settings()
        self._clock = clock
        self._owns_client = client is None
        headers: dict[str, str] = {}
        api_key = self._settings.context7_api_key.get_secret_value()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = client or httpx2.AsyncClient(
            headers=headers,
            timeout=httpx2.Timeout(
                connect=self._settings.context7_connect_timeout_seconds,
                read=self._settings.context7_read_timeout_seconds,
                write=self._settings.context7_write_timeout_seconds,
                pool=self._settings.context7_pool_timeout_seconds,
            ),
            limits=httpx2.Limits(
                max_connections=self._settings.context7_max_connections,
                max_keepalive_connections=self._settings.context7_max_keepalive_connections,
            ),
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def answer(
        self,
        question: str,
        request_id: str | None = None,
        *,
        bypass_cache: bool = False,
    ) -> str:
        _ = bypass_cache
        resolution = await self.resolve_library_id(question, request_id)
        if resolution.library_id is None:
            return no_match_answer()
        result = await self.query_docs(resolution.library_id, question, request_id)
        return result.text

    async def resolve_library_id(
        self,
        question: str,
        request_id: str | None = None,
    ) -> LibraryResolution:
        resolution = await self._call_tool(
            "resolve-library-id",
            {
                "query": question,
                "libraryName": question,
            },
            request_id,
        )
        candidates = tuple(
            dict.fromkeys(
                match.group(1)
                for match in LIBRARY_ID_PATTERN.finditer(resolution)
                if match.group(1)
            ),
        )
        return LibraryResolution(
            library_id=candidates[0] if candidates else None,
            candidates=candidates,
        )

    async def query_docs(
        self,
        library_id: str,
        question: str,
        request_id: str | None = None,
    ) -> Context7DocsResult:
        answer = await self._call_tool(
            "query-docs",
            {
                "libraryId": library_id,
                "query": question,
            },
            request_id,
        )
        normalized = answer.strip()
        max_chars = self._settings.context7_max_answer_chars
        return Context7DocsResult(
            library_id=library_id,
            text=normalize_answer(normalized, max_chars),
            truncated=len(normalized) > max_chars,
        )

    async def _call_tool(
        self,
        tool_name: str,
        arguments: dict[str, str],
        request_id: str | None,
    ) -> str:
        _ = request_id
        started = self._clock()
        attempts = 0
        try:
            async for attempt_state in AsyncRetrying(
                stop=stop_after_attempt(self._settings.context7_max_retries + 1),
                wait=self._wait_strategy,
                retry=retry_if_exception_type(_RetryableContext7Error),
                reraise=True,
            ):
                with attempt_state:
                    attempts += 1
                    return await self._call_tool_once(tool_name, arguments)
        except _RetryableContext7Error as error:
            raise Context7UnavailableError(
                code=error.code,
                message=error.message,
                retryable=True,
                provider_status=error.provider_status,
                attempts=attempts,
                duration_ms=self._elapsed_ms(started),
            ) from error
        raise AssertionError("Context7 retry loop exited unexpectedly")

    async def _call_tool_once(
        self,
        tool_name: str,
        arguments: dict[str, str],
    ) -> str:
        transport = streamable_http_client(
            self._settings.context7_mcp_url,
            http_client=self._client,
        )
        try:
            async with Client(transport) as mcp_client:
                result = await mcp_client.call_tool(tool_name, arguments)
        except httpx2.TimeoutException as error:
            raise _RetryableContext7Error(
                code="CONTEXT7_TIMEOUT",
                message="Context7 请求超时，请稍后重试",
            ) from error
        except (httpx2.NetworkError, MCPError) as error:
            raise _RetryableContext7Error(
                code="CONTEXT7_UNAVAILABLE",
                message="Context7 暂时不可用，请稍后重试",
            ) from error
        except Exception as error:
            raise Context7UnavailableError(
                code="CONTEXT7_INTERNAL_ERROR",
                message="Context7 生成失败",
                retryable=True,
            ) from error

        if result.is_error:
            text = self._extract_text(result.content)
            normalized = text.casefold()
            if "429" in normalized or "rate" in normalized:
                raise _RetryableContext7Error(
                    code="CONTEXT7_RATE_LIMITED",
                    message="Context7 请求频率或额度受限",
                )
            if "401" in normalized or "403" in normalized or "auth" in normalized:
                raise Context7UnavailableError(
                    code="CONTEXT7_AUTH_INVALID",
                    message="Context7 鉴权不可用",
                    retryable=False,
                )
            raise Context7UnavailableError(
                code="CONTEXT7_UPSTREAM_REJECTED",
                message="Context7 检索失败",
                retryable=False,
            )

        text = self._extract_text(result.content)
        if not text:
            raise Context7UnavailableError(
                code="CONTEXT7_RESPONSE_INVALID",
                message="Context7 返回数据无效",
                retryable=True,
            )
        return text

    def _wait_strategy(self, retry_state: RetryCallState) -> float:
        error = retry_state.outcome.exception() if retry_state.outcome is not None else None
        if isinstance(error, _RetryableContext7Error) and error.retry_after is not None:
            return error.retry_after
        base_delay = self._settings.context7_retry_base_delay_seconds
        delay = base_delay * (2 ** (retry_state.attempt_number - 1))
        jitter = (secrets.randbelow(1001) / 1000) * (base_delay / 2)
        return delay + jitter

    def _elapsed_ms(self, started: float) -> int:
        return max(0, round((self._clock() - started) * 1000))

    @staticmethod
    def _extract_text(content: Sequence[object]) -> str:
        parts: list[str] = []
        for item in content:
            if isinstance(item, TextContent) and item.text.strip():
                parts.append(item.text.strip())
        return "\n\n".join(parts)
