"""Client for remote MCP servers speaking the streamable-HTTP transport.

Each ``call_tool`` opens a short-lived MCP session (initialize → call →
close), matching the per-invoke session strategy already used by the
context7/design clients. All failures are normalized into
:class:`RemoteMcpError` with orchestration-facing error codes.
"""

import asyncio
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any, cast

import httpx2
from mcp import Client, MCPError
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult, TextContent

TransportFactory = Callable[[], AbstractAsyncContextManager[Any]]


class RemoteMcpError(Exception):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        retryable: bool = False,
        provider_status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.provider_status = provider_status


@dataclass(frozen=True, slots=True)
class RemoteMcpPayload:
    """Normalized tool result: text note plus optional structured content."""

    text: str
    structured: Mapping[str, Any] | None


class _RetryableRemoteMcpError(Exception):
    def __init__(self, *, code: str, message: str, provider_status: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.provider_status = provider_status


def _as_remote_error(error: Exception) -> RemoteMcpError:
    if isinstance(error, _RetryableRemoteMcpError):
        return RemoteMcpError(
            code=error.code,
            message=error.message,
            retryable=True,
            provider_status=error.provider_status,
        )
    if isinstance(error, RemoteMcpError):
        return error
    mapped = _map_transport_error(error)
    if isinstance(mapped, _RetryableRemoteMcpError):
        return RemoteMcpError(
            code=mapped.code,
            message=mapped.message,
            retryable=True,
            provider_status=mapped.provider_status,
        )
    return mapped


def _map_transport_error(error: Exception) -> RemoteMcpError | _RetryableRemoteMcpError:
    if isinstance(error, httpx2.TimeoutException):
        return _RetryableRemoteMcpError(code="MCP_TIMEOUT", message="远端 MCP 请求超时")
    if isinstance(error, httpx2.HTTPStatusError):
        status = error.response.status_code
        if status in (401, 403):
            return RemoteMcpError(
                code="MCP_AUTH_INVALID",
                message="远端 MCP 服务鉴权失败",
                provider_status=status,
            )
        if status == 429:
            return _RetryableRemoteMcpError(
                code="MCP_RATE_LIMITED",
                message="远端 MCP 服务限流",
                provider_status=status,
            )
        return _RetryableRemoteMcpError(
            code="MCP_UNAVAILABLE",
            message=f"远端 MCP 服务返回 {status}",
            provider_status=status,
        )
    if isinstance(error, (httpx2.HTTPError, MCPError, OSError)):
        return _RetryableRemoteMcpError(
            code="MCP_UNAVAILABLE",
            message="远端 MCP 服务暂时不可用",
        )
    return RemoteMcpError(
        code="MCP_INTERNAL_ERROR",
        message="远端 MCP 调用失败",
        retryable=False,
    )


class RemoteMcpClient:
    def __init__(
        self,
        *,
        endpoint: str,
        headers: Mapping[str, str] | None = None,
        connect_timeout: float = 10.0,
        read_timeout: float = 30.0,
        max_retries: int = 1,
        retry_base_delay: float = 0.2,
        transport_factory: TransportFactory | None = None,
        http_client: httpx2.AsyncClient | None = None,
    ) -> None:
        self._endpoint = endpoint
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._http: httpx2.AsyncClient | None
        if transport_factory is not None:
            # In-memory/alternate transports never touch httpx; skip client
            # creation so nothing leaks an unclosed connection pool.
            self._owns_client = False
            self._http = http_client
            self._transport_factory: TransportFactory = transport_factory
        else:
            self._owns_client = http_client is None
            http = http_client or httpx2.AsyncClient(
                headers=dict(headers or {}),
                timeout=httpx2.Timeout(
                    connect=connect_timeout,
                    read=read_timeout,
                    write=10.0,
                    pool=5.0,
                ),
            )
            self._http = http
            self._transport_factory = lambda: streamable_http_client(
                endpoint, http_client=http
            )

    async def call_tool(
        self,
        name: str,
        arguments: Mapping[str, object],
    ) -> RemoteMcpPayload:
        last_error: _RetryableRemoteMcpError | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return await self._call_tool_once(name, dict(arguments))
            except _RetryableRemoteMcpError as error:
                last_error = error
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_base_delay * (2**attempt))
        assert last_error is not None
        raise RemoteMcpError(
            code=last_error.code,
            message=last_error.message,
            retryable=True,
            provider_status=last_error.provider_status,
        ) from last_error

    async def list_tool_names(self) -> frozenset[str]:
        try:
            async with Client(self._transport_factory()) as client:
                result = await client.list_tools()
        except Exception as error:
            raise _as_remote_error(error) from error
        return frozenset(tool.name for tool in result.tools)

    async def _call_tool_once(
        self,
        name: str,
        arguments: dict[str, object],
    ) -> RemoteMcpPayload:
        try:
            async with Client(self._transport_factory()) as client:
                result = await client.call_tool(name, arguments)
        except (_RetryableRemoteMcpError, RemoteMcpError):
            raise
        except Exception as error:
            raise _as_remote_error(error) from error

        if getattr(result, "is_error", None) is None:
            raise RemoteMcpError(
                code="MCP_INPUT_REQUIRED",
                message="远端 MCP 服务要求额外输入，当前编排不支持",
                retryable=False,
            )
        if result.is_error:
            self._raise_for_error_result(result)
        return _extract_payload(result)

    def _raise_for_error_result(self, result: CallToolResult) -> None:
        text = _extract_text(result.content).casefold()
        if "401" in text or "403" in text or "auth" in text:
            raise RemoteMcpError(
                code="MCP_AUTH_INVALID",
                message="远端 MCP 服务鉴权失败",
                retryable=False,
            )
        if "429" in text or "rate" in text:
            raise _RetryableRemoteMcpError(
                code="MCP_RATE_LIMITED",
                message="远端 MCP 服务限流",
            )
        raise RemoteMcpError(
            code="MCP_UPSTREAM_REJECTED",
            message="远端 MCP 工具执行失败",
            retryable=False,
        )

    async def close(self) -> None:
        if self._owns_client and self._http is not None:
            await self._http.aclose()


def _extract_text(content: Sequence[object]) -> str:
    parts: list[str] = []
    for item in content:
        if isinstance(item, TextContent) and item.text.strip():
            parts.append(item.text.strip())
    return "\n\n".join(parts)


def _extract_payload(result: CallToolResult) -> RemoteMcpPayload:
    text = _extract_text(result.content)
    structured = result.structured_content
    if structured is None:
        return RemoteMcpPayload(text=text, structured=None)
    if isinstance(structured, Mapping):
        return RemoteMcpPayload(
            text=text,
            structured=cast("Mapping[str, Any]", structured),
        )
    return RemoteMcpPayload(text=text or str(structured), structured=None)
