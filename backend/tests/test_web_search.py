"""Unit tests for the default web.search tool and its provider chain."""

from dataclasses import replace
from typing import Any
from uuid import uuid4

import pytest

from app.capabilities.tools.base import ToolContext
from app.capabilities.tools.tavily.client import TavilyUnavailableError
from app.capabilities.tools.web.client import ChainSearchClient, format_keyless_note
from app.capabilities.tools.web.keyless_client import DdgsSearchClient
from app.capabilities.tools.web.tool import WebSearchTool


def _ctx(**overrides: object) -> ToolContext:
    ctx = ToolContext(
        run_id=uuid4(),
        assistant_message_id=uuid4(),
        user_id=uuid4(),
        question="fallback question",
        skill_id="chat",
        sub_skill_id=None,
        params={},
        request_id="req-1",
    )
    return replace(ctx, **overrides)


class _FakeBackend:
    def __init__(self, results: list[dict[str, Any]] | Exception) -> None:
        self._results = results
        self.calls: list[dict[str, Any]] = []

    def __enter__(self) -> "_FakeBackend":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def text(self, query: str, **kwargs: Any) -> list[dict[str, Any]]:
        self.calls.append({"query": query, **kwargs})
        if isinstance(self._results, Exception):
            raise self._results
        return self._results


class _FakeProvider:
    def __init__(self, name: str, note: str | None = None, error: Exception | None = None) -> None:
        self.tool_id = name
        self._note = note
        self._error = error
        self.calls: list[str] = []

    async def search(self, query: str, request_id: str | None = None) -> str:
        self.calls.append(query)
        if self._error is not None:
            raise self._error
        assert self._note is not None
        return self._note

    async def close(self) -> None:
        return


def _search_error(code: str = "SEARCH_UNAVAILABLE") -> TavilyUnavailableError:
    return TavilyUnavailableError(code=code, message="down", retryable=True)


def test_format_keyless_note_maps_ddgs_fields() -> None:
    note = format_keyless_note(
        [{"title": "T", "href": "https://x.test", "body": "B"}],
        max_chars=1000,
    )
    assert "1. T" in note
    assert "https://x.test" in note
    assert "B" in note


@pytest.mark.asyncio
async def test_chain_returns_first_success() -> None:
    primary = _FakeProvider("primary", note="primary note")
    fallback = _FakeProvider("fallback", note="fallback note")
    chain = ChainSearchClient([("primary", primary), ("fallback", fallback)])
    note = await chain.search("q")
    assert note == "primary note"
    assert fallback.calls == []


@pytest.mark.asyncio
async def test_chain_falls_back_on_failure() -> None:
    primary = _FakeProvider("primary", error=_search_error())
    fallback = _FakeProvider("fallback", note="fallback note")
    chain = ChainSearchClient([("primary", primary), ("fallback", fallback)])
    note = await chain.search("q")
    assert note == "fallback note"
    assert primary.calls == ["q"]
    assert fallback.calls == ["q"]


@pytest.mark.asyncio
async def test_chain_raises_last_error_when_all_fail() -> None:
    chain = ChainSearchClient(
        [
            ("a", _FakeProvider("a", error=_search_error("E1"))),
            ("b", _FakeProvider("b", error=_search_error("E2"))),
        ]
    )
    with pytest.raises(TavilyUnavailableError) as exc_info:
        await chain.search("q")
    assert exc_info.value.code == "E2"


@pytest.mark.asyncio
async def test_chain_empty_providers() -> None:
    chain = ChainSearchClient([])
    with pytest.raises(TavilyUnavailableError) as exc_info:
        await chain.search("q")
    assert exc_info.value.code == "SEARCH_NO_PROVIDER"


@pytest.mark.asyncio
async def test_keyless_client_formats_results() -> None:
    backend = _FakeBackend([{"title": "A", "href": "https://a.test", "body": "snippet"}])
    client = DdgsSearchClient(ddgs_factory=lambda: backend, max_results=3)
    note = await client.search("q")
    assert "https://a.test" in note
    assert backend.calls[0]["max_results"] == 3
    assert backend.calls[0]["backend"] == "auto"


@pytest.mark.asyncio
async def test_keyless_client_empty_results_is_retryable_error() -> None:
    backend = _FakeBackend([])
    client = DdgsSearchClient(ddgs_factory=lambda: backend)
    with pytest.raises(TavilyUnavailableError) as exc_info:
        await client.search("q")
    assert exc_info.value.code == "SEARCH_EMPTY"
    assert exc_info.value.retryable is True


@pytest.mark.asyncio
async def test_keyless_client_backend_exception_is_retryable() -> None:
    backend = _FakeBackend(RuntimeError("boom"))
    client = DdgsSearchClient(ddgs_factory=lambda: backend)
    with pytest.raises(TavilyUnavailableError) as exc_info:
        await client.search("q")
    assert exc_info.value.code == "SEARCH_UNAVAILABLE"
    assert exc_info.value.retryable is True


@pytest.mark.asyncio
async def test_keyless_client_timeout() -> None:
    class _SlowBackend(_FakeBackend):
        def text(self, query: str, **kwargs: Any) -> list[dict[str, Any]]:
            import time

            time.sleep(0.2)
            return []

    client = DdgsSearchClient(ddgs_factory=lambda: _SlowBackend([]), timeout_seconds=0.05)
    with pytest.raises(TavilyUnavailableError) as exc_info:
        await client.search("q")
    assert exc_info.value.code == "SEARCH_TIMEOUT"


@pytest.mark.asyncio
async def test_web_search_tool_invoke() -> None:
    tool = WebSearchTool(_FakeProvider("web", note="结果"))
    result = await tool.invoke(_ctx(), {"query": "q"})
    assert result.status == "succeeded"
    assert result.note == "结果"


@pytest.mark.asyncio
async def test_web_search_tool_failure() -> None:
    tool = WebSearchTool(_FakeProvider("web", error=_search_error("E9")))
    result = await tool.invoke(_ctx(), {})
    assert result.status == "failed"
    assert result.error_code == "E9"
    assert result.note is None


def test_factory_builds_tavily_then_keyless(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.capabilities.tools.web.factory as factory_module
    from app.capabilities.tools.config import ToolConfig

    captured: dict[str, Any] = {}

    def fake_tavily(config: object) -> _FakeProvider:
        captured["tavily_config"] = config
        return _FakeProvider("tavily", note="t")

    monkeypatch.setattr(factory_module, "create_tavily_client", fake_tavily)
    tavily_cfg = ToolConfig(
        tool_id="tavily.search_web",
        enabled=True,
        values={"api_key": "tvly-x", "endpoint": "https://t.test"},
    )
    web_cfg = ToolConfig(tool_id="web.search", enabled=True, values={"max_results": 7})

    def fake_get_config(tool_id: str) -> ToolConfig:
        return tavily_cfg if tool_id == "tavily.search_web" else web_cfg

    monkeypatch.setattr(factory_module, "get_tool_config", fake_get_config)
    client = factory_module.create_web_search_client(web_cfg)
    assert isinstance(client, ChainSearchClient)
    names = [name for name, _client in client.providers]
    assert names == ["tavily", "keyless"]
    keyless = client.providers[1][1]
    assert isinstance(keyless, DdgsSearchClient)
    assert keyless.max_results == 7


def test_factory_skips_tavily_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.capabilities.tools.web.factory as factory_module
    from app.capabilities.tools.config import ToolConfig

    def fake_get_config(tool_id: str) -> ToolConfig:
        return ToolConfig(tool_id=tool_id, enabled=True, values={"api_key": ""})

    monkeypatch.setattr(factory_module, "get_tool_config", fake_get_config)
    client = factory_module.create_web_search_client(None)
    assert isinstance(client, ChainSearchClient)
    names = [name for name, _client in client.providers]
    assert names == ["keyless"]
