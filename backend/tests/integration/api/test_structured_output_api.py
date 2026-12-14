from uuid import uuid4

import httpx

from tests.helpers import LAST_LLM_MESSAGES, LAST_RESPONSE_FORMAT, cleanup_user, login


async def test_envelope_skill_persists_structured_content(
    client: httpx.AsyncClient,
) -> None:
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
                "content": {"type": "text", "text": "おはよう"},
                "stream": True,
                "skillId": "learn",
                "subSkillId": "learn-language",
            },
        )
        assert accepted.status_code == 201, accepted.text

        system_message = next(m for m in LAST_LLM_MESSAGES if m.role == "system")
        assert "输出格式要求" in system_message.content
        assert LAST_RESPONSE_FORMAT[-1] == {"type": "json_object"}

        page = await client.get("/api/v1/messages", headers=headers)
        assert page.status_code == 200, page.text
        assistant = next(
            item for item in page.json()["data"]["items"] if item["role"] == "assistant"
        )
        assert assistant["content"]["type"] == "markdown"
        assert "模拟回答" in assistant["content"]["result"]["text"]
    finally:
        await cleanup_user(openid)


async def test_plain_skill_also_uses_envelope(
    client: httpx.AsyncClient,
) -> None:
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
                "content": {"type": "text", "text": "你好"},
                "stream": True,
                "skillId": "chat",
            },
        )
        assert accepted.status_code == 201, accepted.text

        system_message = next(m for m in LAST_LLM_MESSAGES if m.role == "system")
        assert "输出格式要求" in system_message.content
        assert LAST_RESPONSE_FORMAT[-1] == {"type": "json_object"}

        page = await client.get("/api/v1/messages", headers=headers)
        assert page.status_code == 200, page.text
        assistant = next(
            item for item in page.json()["data"]["items"] if item["role"] == "assistant"
        )
        assert assistant["content"]["type"] == "markdown"
        assert assistant["content"]["result"]["text"].startswith("模拟回答")
    finally:
        await cleanup_user(openid)
