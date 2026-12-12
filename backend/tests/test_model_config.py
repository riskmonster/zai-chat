from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import delete

from app.db.models.user import User
from app.db.session import async_session_factory


async def cleanup_user(openid: str) -> None:
    async with async_session_factory() as session, session.begin():
        await session.execute(delete(User).where(User.openid == openid))


async def login(client: httpx.AsyncClient, openid: str) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/auth/wx-login",
        json={"code": f"code:{openid}", "privacyVersion": "2026-11"},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def test_provider_catalog_and_model_config_crud(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        providers = await client.get("/api/v1/llm/providers", headers=headers)
        assert providers.status_code == 200, providers.text
        provider_ids = {item["provider"] for item in providers.json()["data"]["items"]}
        assert {"deepseek", "qwen", "openai", "fastgpt", "custom"} <= provider_ids

        empty = await client.get("/api/v1/me/model-config", headers=headers)
        assert empty.status_code == 200
        assert empty.json()["data"] is None

        missing_key = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={"provider": "deepseek", "model": "deepseek-chat"},
        )
        assert missing_key.status_code == 400
        assert missing_key.json()["code"] == "MODEL_API_KEY_REQUIRED"

        saved = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={
                "provider": "deepseek",
                "model": "deepseek-chat",
                "apiKey": "sk-test-secret-key-1234",
            },
        )
        assert saved.status_code == 200, saved.text
        config = saved.json()["data"]
        assert config["provider"] == "deepseek"
        assert config["model"] == "deepseek-chat"
        assert config["keyHint"] == "1234"
        assert config["hasApiKey"] is True
        assert "apiKey" not in config
        assert "encryptedKey" not in config

        fetched = await client.get("/api/v1/me/model-config", headers=headers)
        assert fetched.json()["data"]["keyHint"] == "1234"

        updated = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={"provider": "qwen", "model": "qwen-plus"},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["data"]["keyHint"] == "1234"

        bad_base = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={
                "provider": "fastgpt",
                "model": "fastgpt",
                "apiBase": "http://insecure.example.com",
                "apiKey": "sk-x",
            },
        )
        assert bad_base.status_code == 400
        assert bad_base.json()["code"] == "MODEL_BASE_URL_INVALID"

        deleted = await client.delete("/api/v1/me/model-config", headers=headers)
        assert deleted.status_code == 204
        assert (await client.get("/api/v1/me/model-config", headers=headers)).json()["data"] is None
    finally:
        await cleanup_user(openid)


async def test_conversation_crud_and_message_scoping(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        created = await client.post(
            "/api/v1/conversations",
            headers=headers,
            json={"title": "测试会话"},
        )
        assert created.status_code == 201, created.text
        conversation = created.json()["data"]
        conversation_id = conversation["id"]
        assert conversation["title"] == "测试会话"

        renamed = await client.put(
            f"/api/v1/conversations/{conversation_id}",
            headers=headers,
            json={"title": "改名后的会话"},
        )
        assert renamed.status_code == 200
        assert renamed.json()["data"]["title"] == "改名后的会话"

        page = await client.get("/api/v1/conversations", headers=headers)
        assert page.status_code == 200
        ids = [item["id"] for item in page.json()["data"]["items"]]
        assert conversation_id in ids

        accepted = await client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "会话内消息"},
                "stream": True,
            },
        )
        assert accepted.status_code == 201, accepted.text

        messages = await client.get(
            f"/api/v1/conversations/{conversation_id}/messages",
            headers=headers,
        )
        assert messages.status_code == 200
        roles = [item["role"] for item in messages.json()["data"]["items"]]
        assert roles == ["user", "assistant"]

        other = await client.post(
            "/api/v1/conversations",
            headers=headers,
            json={"title": "另一个会话"},
        )
        other_id = other.json()["data"]["id"]
        other_messages = await client.get(
            f"/api/v1/conversations/{other_id}/messages",
            headers=headers,
        )
        assert other_messages.json()["data"]["items"] == []

        deleted = await client.delete(
            f"/api/v1/conversations/{conversation_id}",
            headers=headers,
        )
        assert deleted.status_code == 204
        gone = await client.get(
            f"/api/v1/conversations/{conversation_id}",
            headers=headers,
        )
        assert gone.status_code == 404
    finally:
        await cleanup_user(openid)
