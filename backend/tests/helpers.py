"""Shared test doubles and helpers for backend tests.

Pure fakes (LLM stream, WeChat session, tool clients) plus API-level helpers
(`login`, `cleanup_user`, `parse_sse_events`) used by integration/contract/e2e
tests. Import as ``tests.helpers``; backend/ is on ``pythonpath``.
"""

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
from sqlalchemy import delete

from app.db.models.user import User
from app.db.session import async_session_factory
from app.services.llm import LlmChatMessage, LlmStreamChunk, UserLlmCredential
from app.services.wechat import WechatSession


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
LAST_RESPONSE_FORMAT: list[dict[str, object] | None] = []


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


async def cleanup_user(openid: str) -> None:
    async with async_session_factory() as session, session.begin():
        await session.execute(delete(User).where(User.openid == openid))


async def login(client: httpx.AsyncClient, openid: str) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/auth/wx-login",
        json={"code": f"code:{openid}", "privacyVersion": "2026-11"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["code"] == 0
    return payload["data"]


def parse_sse_events(body: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for block in body.strip().split("\n\n"):
        data_line = next(
            (line for line in block.splitlines() if line.startswith("data: ")),
            None,
        )
        if data_line is not None:
            events.append(json.loads(data_line.removeprefix("data: ")))
    return events
