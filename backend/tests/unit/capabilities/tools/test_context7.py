import asyncio
import json
import logging
from collections.abc import Awaitable, Callable

import httpx
import pytest

from app.capabilities.tools.context7.client import (
    Context7UnavailableError,
    HttpContext7Client,
)
from app.core.config import Settings

Sleep = Callable[[float], Awaitable[None]]


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "database_url": "postgresql+asyncpg://unused:unused@127.0.0.1:1/unused",
        "wx_app_id": "test-app-id",
        "jwt_secret": "test-jwt-secret-that-is-at-least-32-characters",
        "context7_api_key": "ctx7sk-test-secret",
        "context7_mcp_url": "https://mcp.context7.test/mcp",
        "context7_max_retries": 0,
        "context7_retry_base_delay_seconds": 0,
        "context7_cache_ttl_seconds": 0,
    }
    values.update(overrides)
    return Settings.model_validate(values)


def success_response(request: httpx.Request, answer: str | None = None) -> httpx.Response:
    payload = json.loads(request.content)
    params = payload["params"]
    tool_name = params["name"]
    if tool_name == "resolve-library-id":
        text = "Available Libraries:\n\n- Context7-compatible library ID: /test/docs"
    else:
        text = answer if answer is not None else f"文档回答：{params['arguments']['query']}"
    rpc_payload = {"result": {"content": [{"type": "text", "text": text}]}}
    return httpx.Response(
        200,
        request=request,
        text=f"event: message\ndata: {json.dumps(rpc_payload, ensure_ascii=False)}\n\n",
    )


async def no_sleep(delay: float) -> None:
    _ = delay


@pytest.mark.asyncio
async def test_shared_client_respects_concurrency_limit() -> None:
    active_requests = 0
    max_active_requests = 0
    provider_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active_requests, max_active_requests, provider_calls
        provider_calls += 1
        active_requests += 1
        max_active_requests = max(max_active_requests, active_requests)
        await asyncio.sleep(0.02)
        active_requests -= 1
        return success_response(request)

    settings = make_settings(context7_max_concurrency=2)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(settings=settings, client=transport_client)
        answers = await asyncio.gather(
            *(client.answer(f"并发问题 {index}", f"req-{index}") for index in range(5)),
        )

    assert len(answers) == 5
    assert provider_calls == 10
    assert max_active_requests == 2


@pytest.mark.asyncio
async def test_identical_concurrent_questions_use_single_flight() -> None:
    provider_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal provider_calls
        provider_calls += 1
        await asyncio.sleep(0.03)
        return success_response(request)

    settings = make_settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(settings=settings, client=transport_client)
        answers = await asyncio.gather(
            *(
                client.answer("  React   useEffect  " if index % 2 == 0 else "react useEffect")
                for index in range(5)
            ),
        )

    assert len(set(answers)) == 1
    assert provider_calls == 2


@pytest.mark.asyncio
async def test_successful_answer_is_cached_until_ttl_expires() -> None:
    current_time = 10.0
    provider_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal provider_calls
        provider_calls += 1
        return success_response(request)

    settings = make_settings(context7_cache_ttl_seconds=10)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(
            settings=settings,
            client=transport_client,
            clock=lambda: current_time,
        )
        await client.answer("React useEffect")
        current_time = 19.9
        await client.answer("react useEffect")
        current_time = 20.1
        await client.answer("React useEffect")

    assert provider_calls == 4


@pytest.mark.asyncio
async def test_health_probe_can_bypass_cached_answer() -> None:
    provider_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal provider_calls
        provider_calls += 1
        return success_response(request)

    settings = make_settings(context7_cache_ttl_seconds=60)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(settings=settings, client=transport_client)
        await client.answer("React useEffect")
        await client.answer("React useEffect", bypass_cache=True)

    assert provider_calls == 4


@pytest.mark.asyncio
async def test_transient_timeout_is_retried() -> None:
    provider_calls = 0
    sleeps: list[float] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal provider_calls
        provider_calls += 1
        if provider_calls == 1:
            raise httpx.ConnectTimeout("连接超时", request=request)
        return success_response(request, answer="重试成功")

    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)

    settings = make_settings(context7_max_retries=1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(
            settings=settings,
            client=transport_client,
            sleep=record_sleep,
        )
        answer = await client.answer("React useEffect")

    assert answer == "重试成功"
    assert provider_calls == 3
    assert len(sleeps) == 1


@pytest.mark.asyncio
async def test_exhausted_timeout_returns_sanitized_provider_error() -> None:
    provider_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal provider_calls
        provider_calls += 1
        raise httpx.ReadTimeout("敏感上游细节", request=request)

    settings = make_settings(context7_max_retries=1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(
            settings=settings,
            client=transport_client,
            sleep=no_sleep,
        )
        with pytest.raises(Context7UnavailableError) as captured:
            await client.answer("React useEffect", "req-timeout")

    error = captured.value
    assert provider_calls == 2
    assert error.code == "CONTEXT7_TIMEOUT"
    assert error.retryable is True
    assert error.attempts == 2
    assert "敏感上游细节" not in str(error)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider_status", "expected_code", "expected_retryable"),
    [
        (401, "CONTEXT7_AUTH_INVALID", False),
        (403, "CONTEXT7_AUTH_INVALID", False),
        (400, "CONTEXT7_UPSTREAM_REJECTED", False),
    ],
)
async def test_non_transient_4xx_is_not_retried(
    provider_status: int,
    expected_code: str,
    expected_retryable: bool,
) -> None:
    provider_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal provider_calls
        provider_calls += 1
        return httpx.Response(provider_status, request=request)

    settings = make_settings(context7_max_retries=3)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(
            settings=settings,
            client=transport_client,
            sleep=no_sleep,
        )
        with pytest.raises(Context7UnavailableError) as captured:
            await client.answer("React useEffect")

    assert provider_calls == 1
    assert captured.value.code == expected_code
    assert captured.value.retryable is expected_retryable


@pytest.mark.asyncio
async def test_rate_limit_honors_retry_after_then_succeeds() -> None:
    provider_calls = 0
    sleeps: list[float] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal provider_calls
        provider_calls += 1
        if provider_calls == 1:
            return httpx.Response(429, headers={"Retry-After": "2"}, request=request)
        return success_response(request, answer="限流恢复")

    async def record_sleep(delay: float) -> None:
        sleeps.append(delay)

    settings = make_settings(context7_max_retries=1)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(
            settings=settings,
            client=transport_client,
            sleep=record_sleep,
        )
        answer = await client.answer("React useEffect")

    assert answer == "限流恢复"
    assert provider_calls == 3
    assert sleeps == [2.0]


@pytest.mark.asyncio
async def test_invalid_provider_response_and_logs_do_not_expose_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    question = "不会出现在日志中的问题"

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"{invalid-json",
            headers={"Content-Type": "application/json"},
            request=request,
        )

    settings = make_settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as transport_client:
        client = HttpContext7Client(settings=settings, client=transport_client)
        with (
            caplog.at_level(logging.WARNING, logger="app.capabilities.tools.context7.client"),
            pytest.raises(Context7UnavailableError) as captured,
        ):
            await client.answer(question, "req-invalid")

    assert captured.value.code == "CONTEXT7_RESPONSE_INVALID"
    assert "ctx7sk-test-secret" not in caplog.text
    assert question not in caplog.text
