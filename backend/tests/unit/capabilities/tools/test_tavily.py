"""Unit tests for the tavily web search tool."""

import json
from collections.abc import Callable
from dataclasses import replace
from uuid import uuid4

import httpx
import pytest

from app.capabilities.tools.base import ToolContext, ToolResult
from app.capabilities.tools.registry import ToolConfig
from app.capabilities.tools.tavily.client import (
    TavilySearchItem,
    TavilyUnavailableError,
    format_search_note,
)
from app.capabilities.tools.tavily.factory import create_tavily_client
from app.capabilities.tools.tavily.rest_client import HttpTavilyClient
from app.capabilities.tools.tavily.tool import TavilySearchTool


def _ctx(**overrides: object) -> ToolContext:
    ctx = ToolContext(
        run_id=uuid4(),
        assistant_message_id=uuid4(),
        user_id=uuid4(),
        question="今天的新闻",
        skill_id="chat",
        sub_skill_id=None,
        params={},
        request_id="req-1",
    )
    return replace(ctx, **overrides)


def test_format_search_note_includes_answer_and_items() -> None:
    note = format_search_note(
        answer="这是直接回答",
        items=[
            TavilySearchItem(title="标题一", url="https://a.test", content="摘要一"),
            TavilySearchItem(title="", url="https://b.test", content="摘要二"),
        ],
        max_chars=4000,
    )
    assert "直接回答：这是直接回答" in note
    assert "1. 标题一" in note
    assert "https://a.test" in note
    assert "2. https://b.test" in note


def test_format_search_note_truncates() -> None:
    note = format_search_note(
        answer="",
        items=[TavilySearchItem(title="t" * 100, url="https://a.test", content="c" * 5000)],
        max_chars=200,
    )
    assert len(note) <= 201
    assert note.endswith("…")


Handler = Callable[[httpx.Request], httpx.Response]


def _client_with(handler: Handler, *, max_retries: int = 0) -> HttpTavilyClient:
    transport = httpx.MockTransport(handler)
    return HttpTavilyClient(
        endpoint="https://tavily.test",
        api_key="tvly-test",
        client=httpx.AsyncClient(transport=transport),
        max_retries=max_retries,
        retry_base_delay=0,
    )


@pytest.mark.asyncio
async def test_search_posts_expected_payload_and_formats() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "answer": "综合回答",
                "results": [
                    {
                        "title": "Result A",
                        "url": "https://a.test",
                        "content": "snippet a",
                        "score": 0.9,
                    }
                ],
            },
        )

    client = _client_with(handler)
    note = await client.search("quantum computing", "req-9")
    assert requests[0].url == httpx.URL("https://tavily.test/search")
    body = json.loads(requests[0].content)
    assert body["api_key"] == "tvly-test"
    assert body["query"] == "quantum computing"
    assert body["include_answer"] is True
    assert requests[0].headers["X-Request-Id"] == "req-9"
    assert "综合回答" in note
    assert "Result A" in note
    await client.close()


@pytest.mark.asyncio
async def test_search_rejects_non_retryable_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "bad key"})

    client = _client_with(handler)
    with pytest.raises(TavilyUnavailableError) as exc_info:
        await client.search("q")
    assert exc_info.value.code == "SEARCH_REQUEST_REJECTED"
    assert exc_info.value.retryable is False
    await client.close()


@pytest.mark.asyncio
async def test_search_retries_retryable_status() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"answer": "", "results": []})

    client = _client_with(handler, max_retries=1)
    note = await client.search("q")
    assert calls == 2
    assert note == ""
    await client.close()


@pytest.mark.asyncio
async def test_tool_invoke_returns_note() -> None:
    class _FakeClient:
        async def search(self, query: str, request_id: str | None = None) -> str:
            assert query == "rust async"
            return "搜索结果"

        async def close(self) -> None:
            return

    tool = TavilySearchTool(_FakeClient())
    result = await tool.invoke(_ctx(), {"query": "rust async"})
    assert result.status == "succeeded"
    assert result.note == "搜索结果"


@pytest.mark.asyncio
async def test_tool_invoke_falls_back_to_question() -> None:
    seen: list[str] = []

    class _FakeClient:
        async def search(self, query: str, request_id: str | None = None) -> str:
            seen.append(query)
            return "ok"

        async def close(self) -> None:
            return

    tool = TavilySearchTool(_FakeClient())
    await tool.invoke(_ctx(question="fallback question"), {})
    assert seen == ["fallback question"]


@pytest.mark.asyncio
async def test_tool_invoke_maps_failure() -> None:
    class _FailingClient:
        async def search(self, query: str, request_id: str | None = None) -> str:
            raise TavilyUnavailableError(code="SEARCH_UNAVAILABLE", message="down", retryable=True)

        async def close(self) -> None:
            return

    tool = TavilySearchTool(_FailingClient())
    result: ToolResult = await tool.invoke(_ctx(), {"query": "q"})
    assert result.status == "failed"
    assert result.error_code == "SEARCH_UNAVAILABLE"
    assert result.note is None


def test_factory_reads_config_values() -> None:
    config = ToolConfig(
        tool_id="tavily.search_web",
        enabled=True,
        values={
            "endpoint": "https://tavily.example.com",
            "api_key": "tvly-x",
            "search_depth": "advanced",
            "max_results": 3,
        },
    )
    client = create_tavily_client(config)
    assert isinstance(client, HttpTavilyClient)
    assert client.endpoint == "https://tavily.example.com"
    assert client.search_depth == "advanced"
    assert client.max_results == 3


def test_factory_defaults_without_config() -> None:
    client = create_tavily_client(None)
    assert isinstance(client, HttpTavilyClient)
    assert client.endpoint == "https://api.tavily.com"
    assert client.search_depth == "basic"
