import asyncio
import json
import logging
import re
import secrets
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.capabilities.tools.context7.types import Context7DocsResult, LibraryResolution
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = frozenset({500, 502, 503, 504})
LIBRARY_ID_PATTERN = re.compile(r"Context7-compatible library ID:\s*(/\S+)")


class Context7UnavailableError(Exception):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        retryable: bool,
        status_code: int | None = None,
        provider_status: int | None = None,
        attempts: int = 0,
        duration_ms: int = 0,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.status_code = status_code
        self.provider_status = provider_status
        self.attempts = attempts
        self.duration_ms = duration_ms


class McpModel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class McpContent(McpModel):
    type: str
    text: str | None = None


class McpToolResult(McpModel):
    content: list[McpContent] = Field(default_factory=list[McpContent])
    is_error: bool | None = Field(default=None, alias="isError")


class McpRpcError(McpModel):
    code: int
    message: str


class McpRpcResponse(McpModel):
    result: McpToolResult | None = None
    error: McpRpcError | None = None


class Context7Client(Protocol):
    async def resolve_library_id(
        self,
        question: str,
        request_id: str | None = None,
    ) -> LibraryResolution: ...

    async def query_docs(
        self,
        library_id: str,
        question: str,
        request_id: str | None = None,
    ) -> Context7DocsResult: ...

    async def answer(
        self,
        question: str,
        request_id: str | None = None,
        *,
        bypass_cache: bool = False,
    ) -> str: ...

    async def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class CachedAnswer:
    answer: str
    expires_at: float


class HttpContext7Client:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        client: httpx.AsyncClient | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings if settings is not None else get_settings()
        self._clock = clock
        self._sleep = sleep
        self._semaphore = asyncio.Semaphore(self._settings.context7_max_concurrency)
        self._cache: OrderedDict[str, CachedAnswer] = OrderedDict()
        self._inflight: dict[str, asyncio.Task[str]] = {}
        self._lock = asyncio.Lock()
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(
                connect=self._settings.context7_connect_timeout_seconds,
                read=self._settings.context7_read_timeout_seconds,
                write=self._settings.context7_write_timeout_seconds,
                pool=self._settings.context7_pool_timeout_seconds,
            ),
            limits=httpx.Limits(
                max_connections=self._settings.context7_max_connections,
                max_keepalive_connections=self._settings.context7_max_keepalive_connections,
            ),
            headers={"User-Agent": "zai-chat-context7-client/2.0"},
        )

    async def close(self) -> None:
        tasks = list(self._inflight.values())
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._inflight.clear()
        self._cache.clear()
        if self._owns_client:
            await self._client.aclose()

    async def answer(
        self,
        question: str,
        request_id: str | None = None,
        *,
        bypass_cache: bool = False,
    ) -> str:
        normalized = " ".join(question.split())
        if not normalized:
            return no_match_answer()

        cache_key = normalized.casefold()
        async with self._lock:
            if not bypass_cache:
                cached = self._cache.get(cache_key)
                if cached is not None:
                    if cached.expires_at > self._clock():
                        self._cache.move_to_end(cache_key)
                        return cached.answer
                    self._cache.pop(cache_key)
            task = self._inflight.get(cache_key)
            if task is None:
                task = asyncio.create_task(self._answer_with_limit(normalized, request_id))
                self._inflight[cache_key] = task

        try:
            answer = await task
        except (Exception, asyncio.CancelledError):
            async with self._lock:
                if self._inflight.get(cache_key) is task:
                    self._inflight.pop(cache_key, None)
            raise

        ttl = 0 if bypass_cache else self._settings.context7_cache_ttl_seconds
        async with self._lock:
            if ttl > 0:
                self._cache[cache_key] = CachedAnswer(answer, self._clock() + ttl)
                self._cache.move_to_end(cache_key)
                while len(self._cache) > 100:
                    self._cache.popitem(last=False)
            if self._inflight.get(cache_key) is task:
                self._inflight.pop(cache_key, None)
        return answer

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

    async def _answer_with_limit(self, question: str, request_id: str | None) -> str:
        async with self._semaphore:
            return await self._resolve_and_query(question, request_id)

    async def _resolve_and_query(self, question: str, request_id: str | None) -> str:
        resolution = await self._call_tool(
            "resolve-library-id",
            {
                "query": question,
                "libraryName": question,
            },
            request_id,
        )
        match = LIBRARY_ID_PATTERN.search(resolution)
        if match is None:
            return no_match_answer()

        answer = await self._call_tool(
            "query-docs",
            {
                "libraryId": match.group(1),
                "query": question,
            },
            request_id,
        )
        normalized = answer.strip()
        return normalize_answer(normalized, self._settings.context7_max_answer_chars)

    async def _call_tool(
        self,
        tool_name: str,
        arguments: dict[str, str],
        request_id: str | None,
    ) -> str:
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        api_key = self._settings.context7_api_key.get_secret_value()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        max_attempts = self._settings.context7_max_retries + 1
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments,
            },
        }

        for attempt in range(1, max_attempts + 1):
            started = self._clock()
            try:
                response = await self._client.post(
                    self._settings.context7_mcp_url,
                    headers=headers,
                    json=payload,
                )
            except (
                httpx.ConnectError,
                httpx.ConnectTimeout,
                httpx.ReadTimeout,
                httpx.RemoteProtocolError,
            ) as error:
                duration_ms = elapsed_ms(started, self._clock())
                if attempt < max_attempts:
                    await self._retry_sleep(attempt, None)
                    continue
                raise Context7UnavailableError(
                    code=context7_error_code(error),
                    message="Context7 请求超时，请稍后重试",
                    retryable=True,
                    attempts=attempt,
                    duration_ms=duration_ms,
                ) from error

            provider_status = response.status_code
            quota_tier = response.headers.get("context7-quota-tier", "unknown")
            duration_ms = elapsed_ms(started, self._clock())

            if provider_status in RETRYABLE_STATUS_CODES and attempt < max_attempts:
                log_failure(
                    request_id,
                    tool_name,
                    provider_status,
                    attempt,
                    duration_ms,
                    quota_tier,
                )
                await self._retry_sleep(attempt, response.headers.get("retry-after"))
                continue

            if provider_status in (401, 403):
                log_failure(
                    request_id,
                    tool_name,
                    provider_status,
                    attempt,
                    duration_ms,
                    quota_tier,
                )
                raise Context7UnavailableError(
                    code="CONTEXT7_AUTH_INVALID",
                    message="Context7 鉴权不可用",
                    retryable=False,
                    provider_status=provider_status,
                    attempts=attempt,
                    duration_ms=duration_ms,
                )
            if provider_status == 429:
                log_failure(
                    request_id,
                    tool_name,
                    provider_status,
                    attempt,
                    duration_ms,
                    quota_tier,
                )
                if attempt < max_attempts:
                    await self._retry_sleep(attempt, response.headers.get("retry-after"))
                    continue
                raise Context7UnavailableError(
                    code="CONTEXT7_RATE_LIMITED",
                    message="Context7 请求频率或额度受限",
                    retryable=True,
                    provider_status=provider_status,
                    attempts=attempt,
                    duration_ms=duration_ms,
                )
            if provider_status >= 400:
                log_failure(
                    request_id,
                    tool_name,
                    provider_status,
                    attempt,
                    duration_ms,
                    quota_tier,
                )
                raise Context7UnavailableError(
                    code="CONTEXT7_UPSTREAM_REJECTED",
                    message="Context7 检索失败",
                    retryable=provider_status >= 500,
                    provider_status=provider_status,
                    attempts=attempt,
                    duration_ms=duration_ms,
                )

            try:
                rpc_response = parse_mcp_response(response.text)
                if rpc_response.error is not None:
                    raise ValueError(rpc_response.error.message)
                if rpc_response.result is None:
                    raise ValueError("missing MCP result")
            except ValueError as error:
                log_failure(
                    request_id,
                    tool_name,
                    provider_status,
                    attempt,
                    duration_ms,
                    quota_tier,
                )
                if attempt < max_attempts:
                    await self._retry_sleep(attempt, None)
                    continue
                raise Context7UnavailableError(
                    code="CONTEXT7_RESPONSE_INVALID",
                    message="Context7 返回数据无效",
                    retryable=True,
                    provider_status=provider_status,
                    attempts=attempt,
                    duration_ms=duration_ms,
                ) from error

            log_success(request_id, tool_name, provider_status, duration_ms, quota_tier)
            if rpc_response.result.is_error is True:
                return ""
            return extract_mcp_text(rpc_response.result)

        raise AssertionError("Context7 retry loop exited unexpectedly")

    async def _retry_sleep(self, attempt: int, retry_after: str | None) -> None:
        retry_after_seconds = parse_retry_after(retry_after)
        if retry_after_seconds is not None:
            await self._sleep(retry_after_seconds)
            return
        base_delay = self._settings.context7_retry_base_delay_seconds
        delay = base_delay * (2 ** (attempt - 1))
        jitter = (secrets.randbelow(1001) / 1000) * (base_delay / 2)
        await self._sleep(delay + jitter)


def parse_mcp_response(text: str) -> McpRpcResponse:
    raw_payloads: list[object] = []
    for block in text.strip().split("\n\n"):
        for line in block.splitlines():
            if line.startswith("data: "):
                raw_payloads.append(json.loads(line.removeprefix("data: ")))
    if not raw_payloads:
        raw_payloads.append(json.loads(text))

    for payload in raw_payloads:
        response = McpRpcResponse.model_validate(payload)
        if response.result is not None or response.error is not None:
            return response
    raise ValueError("MCP response did not contain a result")


def extract_mcp_text(result: McpToolResult) -> str:
    parts = [
        content.text.strip()
        for content in result.content
        if content.type == "text" and content.text is not None and content.text.strip()
    ]
    return "\n\n".join(parts)


def context7_error_code(error: httpx.HTTPError) -> str:
    if isinstance(error, httpx.TimeoutException):
        return "CONTEXT7_TIMEOUT"
    return "CONTEXT7_UNAVAILABLE"


def elapsed_ms(started: float, finished: float) -> int:
    return max(0, round((finished - started) * 1000))


def parse_retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None
    return max(0.0, min(seconds, 60.0))


def log_success(
    request_id: str | None,
    tool_name: str,
    provider_status: int,
    duration_ms: int,
    quota_tier: str,
) -> None:
    logger.info(
        "context7_request_completed request_id=%s tool=%s provider_status=%s "
        "duration_ms=%s quota_tier=%s",
        request_id or "-",
        tool_name,
        provider_status,
        duration_ms,
        quota_tier,
    )


def log_failure(
    request_id: str | None,
    tool_name: str,
    provider_status: int,
    attempt: int,
    duration_ms: int,
    quota_tier: str,
) -> None:
    logger.warning(
        "context7_request_failed request_id=%s tool=%s provider_status=%s attempt=%s "
        "duration_ms=%s quota_tier=%s",
        request_id or "-",
        tool_name,
        provider_status,
        attempt,
        duration_ms,
        quota_tier,
    )


def no_match_answer() -> str:
    return "Context7 未找到与该问题匹配的文档。请补充具体技术栈、库名或版本。"


def normalize_answer(answer: str, max_chars: int) -> str:
    if not answer:
        return no_match_answer()
    return answer if len(answer) <= max_chars else f"{answer[: max_chars - 1]}…"
