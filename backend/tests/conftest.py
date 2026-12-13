import contextlib
import json
from collections.abc import AsyncIterator
from uuid import UUID

import httpx
import pytest
import pytest_asyncio

from app.capabilities.tools import Context7Tool, DesignReferenceTool, ToolHost
from app.core.config import get_settings
from app.main import app
from app.services import generation
from app.services.generation import execute_run
from app.services.llm import LlmChatMessage, LlmStreamChunk, UserLlmCredential
from app.services.run_dispatch import InlineRunDispatcher
from app.services.run_events import RunEventBroker, RunEventPublisher
from app.services.wechat import WechatSession, get_wechat_client


class FakeWechatSessionClient:
    async def exchange_code(self, code: str) -> WechatSession:
        if not code.startswith("code:"):
            raise RuntimeError("unexpected test code")
        return WechatSession(openid=code.removeprefix("code:"), unionid=None)


class FakeContext7Client:
    async def answer(
        self,
        question: str,
        request_id: str | None = None,
        *,
        bypass_cache: bool = False,
    ) -> str:
        _ = request_id
        _ = bypass_cache
        return f"Context7 answer for: {question}"

    async def close(self) -> None:
        return


class FakeDesignClient:
    async def search(self, query: str, request_id: str | None = None) -> str:
        _ = request_id
        return f"Design references for: {query}"

    async def close(self) -> None:
        return


FAKE_CREDENTIAL = UserLlmCredential(
    provider="custom",
    model="fake-model",
    api_base="https://fake-llm.test/v1",
    api_key="fake-key",
    key_hint="akey",
)

LAST_LLM_MESSAGES: list[LlmChatMessage] = []


async def fake_check_message_content(
    *,
    openid: str,
    content: str,
    client: object = None,
) -> None:
    _ = openid
    _ = content
    _ = client


async def fake_resolve_credential(session: object, *, user_id: object) -> UserLlmCredential:
    _ = session
    _ = user_id
    return FAKE_CREDENTIAL


LAST_RESPONSE_FORMAT: list[dict[str, object] | None] = []


async def fake_stream_chat_completion(
    credential: UserLlmCredential,
    messages: list[LlmChatMessage],
    *,
    max_tokens: int,
    timeout_seconds: float,
    response_format: dict[str, object] | None = None,
) -> AsyncIterator[LlmStreamChunk]:
    _ = credential
    _ = max_tokens
    _ = timeout_seconds
    LAST_RESPONSE_FORMAT.append(response_format)
    LAST_LLM_MESSAGES.clear()
    LAST_LLM_MESSAGES.extend(messages)
    question = next(
        (m.content for m in reversed(messages) if m.role == "user"),
        "",
    )
    if response_format is not None:
        answer = json.dumps(
            {"type": "markdown", "result": {"text": f"模拟回答：{question}"}},
            ensure_ascii=False,
        )
    else:
        answer = f"模拟回答：{question}"
    for index in range(0, len(answer), 4):
        yield LlmStreamChunk(text=answer[index : index + 4])
    yield LlmStreamChunk(
        usage={"promptTokens": 10, "completionTokens": 5, "totalTokens": 15},
        finish_reason="stop",
    )


def _build_dispatcher() -> InlineRunDispatcher:
    publisher = RunEventPublisher()
    app.state.context7_client = FakeContext7Client()
    tool_host = ToolHost(
        get_settings(),
        factories={
            "context7.query_docs": lambda _settings, _config: Context7Tool(
                app.state.context7_client
            ),
            "design.search_reference": lambda _settings, _config: DesignReferenceTool(
                FakeDesignClient()
            ),
        },
    )
    app.state.tool_host = tool_host

    async def _execute(run_id: UUID) -> None:
        await execute_run(run_id, tool_host.registry(), publisher)

    return InlineRunDispatcher(_execute)


@pytest_asyncio.fixture
async def client(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[httpx.AsyncClient]:
    app.dependency_overrides[get_wechat_client] = lambda: FakeWechatSessionClient()
    app.state.run_event_broker = RunEventBroker()
    app.state.run_dispatcher = _build_dispatcher()
    monkeypatch.setattr(
        generation,
        "resolve_user_llm_credential",
        fake_resolve_credential,
    )
    monkeypatch.setattr(
        generation,
        "stream_chat_completion",
        fake_stream_chat_completion,
    )
    monkeypatch.setattr(
        generation,
        "check_message_content",
        fake_check_message_content,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        yield http_client
    app.dependency_overrides.clear()
    for attr in ("context7_client", "tool_host", "run_event_broker", "run_dispatcher"):
        with contextlib.suppress(AttributeError):
            delattr(app.state, attr)
