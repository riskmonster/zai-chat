"""MCP client for the design reference service.

Calls the remote ``find`` tool over streamable HTTP and normalizes the result
into a compact plain-text reference note for prompt injection.
"""

import json
import logging
import secrets
import time
from collections.abc import Callable
from typing import Any, cast

import httpx2
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client
from tenacity import AsyncRetrying, RetryCallState, retry_if_exception_type, stop_after_attempt

from app.capabilities.tools.design.client import (
    DesignUnavailableError,
    extract_text,
)

logger = logging.getLogger(__name__)

FIND_TOOL_NAME = "find"
DEFAULT_MAX_RESULTS = 6
DEFAULT_MAX_ANSWER_CHARS = 4000


class _RetryableDesignError(Exception):
    def __init__(self, *, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class McpDesignClient:
    def __init__(
        self,
        *,
        endpoint: str,
        api_key: str = "",
        connect_timeout: float = 10.0,
        read_timeout: float = 20.0,
        write_timeout: float = 10.0,
        pool_timeout: float = 5.0,
        max_connections: int = 4,
        max_keepalive_connections: int = 2,
        max_retries: int = 1,
        retry_base_delay: float = 0.2,
        max_answer_chars: int = DEFAULT_MAX_ANSWER_CHARS,
        clock: Callable[[], float] = time.monotonic,
        client: httpx2.AsyncClient | None = None,
    ) -> None:
        self._endpoint = endpoint
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._max_answer_chars = max_answer_chars
        self._clock = clock
        self._owns_client = client is None
        headers = {"User-Agent": "zai-chat-design-client/1.0"}
        if api_key:
            headers["x-api-key"] = api_key
        self._client = client or httpx2.AsyncClient(
            headers=headers,
            timeout=httpx2.Timeout(
                connect=connect_timeout,
                read=read_timeout,
                write=write_timeout,
                pool=pool_timeout,
            ),
            limits=httpx2.Limits(
                max_connections=max_connections,
                max_keepalive_connections=max_keepalive_connections,
            ),
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def search(self, query: str, request_id: str | None = None) -> str:
        _ = request_id
        started = self._clock()
        attempts = 0
        try:
            async for attempt_state in AsyncRetrying(
                stop=stop_after_attempt(self._max_retries + 1),
                wait=self._wait_strategy,
                retry=retry_if_exception_type(_RetryableDesignError),
                reraise=True,
            ):
                with attempt_state:
                    attempts += 1
                    return await self._search_once(query)
        except _RetryableDesignError as error:
            raise DesignUnavailableError(
                code=error.code,
                message=error.message,
                retryable=True,
                attempts=attempts,
                duration_ms=self._elapsed_ms(started),
            ) from error
        raise AssertionError("design retry loop exited unexpectedly")

    async def _search_once(self, query: str) -> str:
        transport = streamable_http_client(self._endpoint, http_client=self._client)
        try:
            async with Client(transport) as mcp_client:
                result = await mcp_client.call_tool(
                    FIND_TOOL_NAME,
                    {"query": query, "limit": DEFAULT_MAX_RESULTS},
                )
        except httpx2.TimeoutException as error:
            raise _RetryableDesignError(
                code="DESIGN_TIMEOUT",
                message="设计参考服务请求超时",
            ) from error
        except (httpx2.NetworkError, MCPError) as error:
            raise _RetryableDesignError(
                code="DESIGN_UNAVAILABLE",
                message="设计参考服务暂时不可用",
            ) from error
        except Exception as error:
            raise DesignUnavailableError(
                code="DESIGN_INTERNAL_ERROR",
                message="设计参考生成失败",
                retryable=True,
            ) from error

        if result.is_error:
            text = extract_text(result.content)
            normalized = text.casefold()
            if "401" in normalized or "403" in normalized or "auth" in normalized:
                raise DesignUnavailableError(
                    code="DESIGN_AUTH_INVALID",
                    message="设计参考服务鉴权失败",
                    retryable=False,
                )
            if "429" in normalized or "rate" in normalized:
                raise _RetryableDesignError(
                    code="DESIGN_RATE_LIMITED",
                    message="设计参考服务请求频率受限",
                )
            raise DesignUnavailableError(
                code="DESIGN_UPSTREAM_REJECTED",
                message="设计参考检索失败",
                retryable=False,
            )

        text = extract_text(result.content)
        if not text:
            raise DesignUnavailableError(
                code="DESIGN_RESPONSE_INVALID",
                message="设计参考服务返回数据无效",
                retryable=True,
            )
        return self._format(text)

    def _format(self, raw: str) -> str:
        payload: object
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return self._cap(raw.strip())
        if not isinstance(payload, dict):
            return self._cap(raw.strip())
        results = cast("dict[str, Any]", payload).get("results")
        if not isinstance(results, list):
            return self._cap(raw.strip())
        lines: list[str] = []
        for item in cast("list[Any]", results)[:DEFAULT_MAX_RESULTS]:
            if not isinstance(item, dict):
                continue
            entry = cast("dict[str, Any]", item)
            title = self._first_str(entry, "title", "name", "componentName")
            url = self._first_str(entry, "url", "previewUrl", "href")
            desc = self._first_str(entry, "description", "summary", "tagline")
            line = "- " + " — ".join(part for part in (title, url, desc) if part)
            if line != "- ":
                lines.append(line)
        if not lines:
            return self._cap(raw.strip())
        return self._cap("\n".join(lines))

    @staticmethod
    def _first_str(item: dict[str, Any], *keys: str) -> str:
        for key in keys:
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    def _cap(self, text: str) -> str:
        return text[: self._max_answer_chars]

    def _wait_strategy(self, retry_state: RetryCallState) -> float:
        base_delay = self._retry_base_delay
        delay = base_delay * (2 ** (retry_state.attempt_number - 1))
        jitter = (secrets.randbelow(1001) / 1000) * (base_delay / 2)
        return delay + jitter

    def _elapsed_ms(self, started: float) -> int:
        return max(0, round((self._clock() - started) * 1000))
