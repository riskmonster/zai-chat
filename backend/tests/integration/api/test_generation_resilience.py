"""Generation resilience: empty-answer retry, blank-history filtering,
and conversation-level skill inheritance."""

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.llm import LlmChatMessage, LlmStreamChunk, UserLlmCredential
from app.db.session import async_session_factory
from app.domains.chat.generation import stream as generation_stream
from app.repositories.chat.conversations import ensure_default_conversation
from app.repositories.chat.messages import insert_assistant_message, insert_user_message
from tests.helpers import LAST_LLM_MESSAGES, cleanup_user, login


def _usage_chunk() -> LlmStreamChunk:
    return LlmStreamChunk(
        usage={"promptTokens": 10, "completionTokens": 5, "totalTokens": 15},
        finish_reason="stop",
    )


async def test_empty_llm_answer_retries_once_then_fails(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    async def blank_stream(
        credential: UserLlmCredential,
        messages: list[LlmChatMessage],
        *,
        max_tokens: int,
        timeout_seconds: float,
        response_format: dict[str, object] | None = None,
    ) -> AsyncIterator[LlmStreamChunk]:
        nonlocal calls
        _ = credential, messages, max_tokens, timeout_seconds, response_format
        calls += 1
        yield LlmStreamChunk(text="   \n  ")
        yield _usage_chunk()

    monkeypatch.setattr(generation_stream, "stream_chat_completion", blank_stream)

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "空响应测试"},
                "stream": True,
            },
        )
        assert accepted.status_code == 201, accepted.text
        run_id = accepted.json()["data"]["runId"]

        run = await client.get(f"/api/v1/runs/{run_id}", headers=headers)
        assert run.json()["data"]["status"] == "failed"
        assert run.json()["data"]["errorCode"] == "MODEL_EMPTY_RESPONSE"
        assert calls == 2

        page = await client.get(f"/api/v1/conversations/{user_id}/messages", headers=headers)
        assistant = page.json()["data"]["items"][1]
        assert assistant["status"] == "failed"
        assert assistant["errorCode"] == "MODEL_EMPTY_RESPONSE"
    finally:
        await cleanup_user(openid)


async def test_empty_answer_recovers_on_retry(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    async def flaky_stream(
        credential: UserLlmCredential,
        messages: list[LlmChatMessage],
        *,
        max_tokens: int,
        timeout_seconds: float,
        response_format: dict[str, object] | None = None,
    ) -> AsyncIterator[LlmStreamChunk]:
        nonlocal calls
        _ = credential, messages, max_tokens, timeout_seconds, response_format
        calls += 1
        if calls == 1:
            yield LlmStreamChunk(text="  ")
        else:
            payload = json.dumps(
                {"type": "markdown", "result": {"text": "重试后恢复"}},
                ensure_ascii=False,
            )
            for index in range(0, len(payload), 4):
                yield LlmStreamChunk(text=payload[index : index + 4])
        yield _usage_chunk()

    monkeypatch.setattr(generation_stream, "stream_chat_completion", flaky_stream)

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "偶发空响应"},
                "stream": True,
            },
        )
        assert accepted.status_code == 201, accepted.text
        run_id = accepted.json()["data"]["runId"]

        run = await client.get(f"/api/v1/runs/{run_id}", headers=headers)
        assert run.json()["data"]["status"] == "completed"
        assert calls == 2

        page = await client.get(f"/api/v1/conversations/{user_id}/messages", headers=headers)
        assistant = page.json()["data"]["items"][1]
        assert assistant["status"] == "completed"
        assert assistant["content"]["result"]["text"] == "重试后恢复"
    finally:
        await cleanup_user(openid)


async def _seed_history(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
) -> None:
    now = datetime.now(UTC)
    await ensure_default_conversation(session, user_id=user_id, now=now)
    await insert_user_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=uuid4(),
        content={"type": "text", "text": "历史问题"},
        request_id="seed",
        now=now,
    )
    await insert_assistant_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=uuid4(),
        content=cast("dict[str, str]", {"type": "markdown", "result": {"text": "   "}}),
        status="completed",
        request_id="seed",
        now=now,
    )
    await insert_assistant_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=uuid4(),
        content=cast("dict[str, str]", {"type": "markdown", "result": {"text": "正常历史回答"}}),
        status="completed",
        request_id="seed",
        now=now,
    )


async def test_blank_history_rows_are_excluded_from_prompt(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = UUID(auth["user"]["id"])

        async with async_session_factory() as session, session.begin():
            await _seed_history(session, user_id=user_id, conversation_id=user_id)

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "新问题"},
                "stream": True,
            },
        )
        assert accepted.status_code == 201, accepted.text

        histories = [m.content for m in LAST_LLM_MESSAGES if m.role in ("user", "assistant")]
        assert "正常历史回答" in histories
        assert all(content.strip() for content in histories)
        assert "   " not in histories
    finally:
        await cleanup_user(openid)


async def test_conversation_inherits_skill_context(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        first = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "通勤穿搭建议"},
                "stream": True,
                "skillId": "wear",
                "subSkillId": "wear-commute",
            },
        )
        assert first.status_code == 201, first.text

        conversation = await client.get(f"/api/v1/conversations/{user_id}", headers=headers)
        assert conversation.status_code == 200, conversation.text
        data = conversation.json()["data"]
        assert data["skillId"] == "wear"
        assert data["subSkillId"] == "wear-commute"

        LAST_LLM_MESSAGES.clear()
        second = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "那周末呢"},
                "stream": True,
            },
        )
        assert second.status_code == 201, second.text

        async with async_session_factory() as session:
            from app.db.models.generation_run import GenerationRun

            run = await session.get(GenerationRun, UUID(second.json()["data"]["runId"]))
        assert run is not None
        assert run.skill_id == "wear"
        assert run.sub_skill_id == "wear-commute"

        system_message = next(m for m in LAST_LLM_MESSAGES if m.role == "system")
        assert "穿搭顾问" in system_message.content
    finally:
        await cleanup_user(openid)
