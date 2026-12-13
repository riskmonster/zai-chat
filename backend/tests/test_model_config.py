from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.models.user import User
from app.db.models.user_model_config import UserModelConfig
from app.db.session import async_session_factory
from app.services.llm import (
    ModelCredentialError,
    credential_from_config,
    resolve_user_llm_credential,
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
    return response.json()["data"]


async def test_provider_catalog_and_model_config_crud(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        providers = await client.get("/api/v1/llm/providers", headers=headers)
        assert providers.status_code == 200, providers.text
        provider_ids = {item["provider"] for item in providers.json()["data"]["items"]}
        assert {"deepseek", "qwen", "zhipu", "moonshot"} <= provider_ids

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
                "provider": "deepseek",
                "model": "deepseek-chat",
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


@pytest.fixture
def platform_llm_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("PLATFORM_LLM_API_KEY", "sk-platform-test-key")
    monkeypatch.setenv("PLATFORM_LLM_ENABLED", "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def test_managed_key_flow(client: httpx.AsyncClient, platform_llm_env: None) -> None:
    _ = platform_llm_env
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        providers = await client.get("/api/v1/llm/providers", headers=headers)
        assert providers.status_code == 200
        by_id = {item["provider"]: item for item in providers.json()["data"]["items"]}
        assert by_id["deepseek"]["managedKeyAvailable"] is True
        assert by_id["qwen"]["managedKeyAvailable"] is False

        conflict = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={
                "provider": "deepseek",
                "model": "deepseek-chat",
                "apiKey": "sk-user-key-12345",
                "useManagedKey": True,
            },
        )
        assert conflict.status_code == 400
        assert conflict.json()["code"] == "MODEL_CONFIG_CONFLICT"

        unsupported = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={"provider": "qwen", "model": "qwen-plus", "useManagedKey": True},
        )
        assert unsupported.status_code == 503
        assert unsupported.json()["code"] == "MODEL_MANAGED_KEY_UNAVAILABLE"

        saved = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={
                "provider": "deepseek",
                "model": "deepseek-chat",
                "useManagedKey": True,
            },
        )
        assert saved.status_code == 200, saved.text
        config = saved.json()["data"]
        assert config["keySource"] == "platform"
        assert config["hasApiKey"] is False
        assert config["keyHint"] == "平台托管"
        assert config["isEnabled"] is True

        fetched = await client.get("/api/v1/me/model-config", headers=headers)
        assert fetched.json()["data"]["keySource"] == "platform"

        switch_to_byok_without_key = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={"provider": "deepseek", "model": "deepseek-chat"},
        )
        assert switch_to_byok_without_key.status_code == 400
        assert switch_to_byok_without_key.json()["code"] == "MODEL_API_KEY_REQUIRED"

        byok = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={
                "provider": "deepseek",
                "model": "deepseek-chat",
                "apiKey": "sk-user-key-12345",
            },
        )
        assert byok.status_code == 200
        assert byok.json()["data"]["keySource"] == "user"
        assert byok.json()["data"]["hasApiKey"] is True
    finally:
        await cleanup_user(openid)


async def test_managed_key_unavailable_without_platform_key(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        providers = await client.get("/api/v1/llm/providers", headers=headers)
        by_id = {item["provider"]: item for item in providers.json()["data"]["items"]}
        assert by_id["deepseek"]["managedKeyAvailable"] is False

        saved = await client.put(
            "/api/v1/me/model-config",
            headers=headers,
            json={
                "provider": "deepseek",
                "model": "deepseek-chat",
                "useManagedKey": True,
            },
        )
        assert saved.status_code == 503
        assert saved.json()["code"] == "MODEL_MANAGED_KEY_UNAVAILABLE"
    finally:
        await cleanup_user(openid)


def test_credential_from_config_platform_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PLATFORM_LLM_API_KEY", "sk-platform-test-key")
    monkeypatch.setenv("PLATFORM_LLM_ENABLED", "true")
    get_settings.cache_clear()
    try:
        config = UserModelConfig(
            user_id=uuid4(),
            provider="deepseek",
            model="deepseek-chat",
            api_base=None,
            encrypted_key="",
            key_hint="平台托管",
            key_source="platform",
            is_enabled=True,
        )
        credential = credential_from_config(config)
        assert credential.key_source == "platform"
        assert credential.provider == "deepseek"
        assert credential.model == "deepseek-chat"
        assert credential.api_base == "https://api.deepseek.com/v1"
        assert credential.api_key == "sk-platform-test-key"
    finally:
        get_settings.cache_clear()


def test_credential_from_config_platform_disabled() -> None:
    config = UserModelConfig(
        user_id=uuid4(),
        provider="deepseek",
        model="deepseek-chat",
        api_base=None,
        encrypted_key="",
        key_hint="平台托管",
        key_source="platform",
        is_enabled=True,
    )
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setenv("PLATFORM_LLM_ENABLED", "false")
        monkeypatch.setenv("PLATFORM_LLM_API_KEY", "")
        get_settings.cache_clear()
        try:
            with pytest.raises(ModelCredentialError) as error:
                credential_from_config(config)
            assert error.value.code == "MODEL_MANAGED_KEY_UNAVAILABLE"
        finally:
            get_settings.cache_clear()


def _platform_default_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_LLM_API_KEY", "sk-platform-test-key")
    monkeypatch.setenv("PLATFORM_LLM_BASE_URL", "https://llm.example.com/v1")
    monkeypatch.setenv("PLATFORM_LLM_MODEL", "platform-chat")
    monkeypatch.setenv("PLATFORM_LLM_ENABLED", "true")
    get_settings.cache_clear()


async def test_resolve_credential_falls_back_to_platform_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _platform_default_env(monkeypatch)
    try:
        async with async_session_factory() as session:
            credential = await resolve_user_llm_credential(session, user_id=uuid4())
        assert credential is not None
        assert credential.key_source == "platform"
        assert credential.provider == "platform"
        assert credential.model == "platform-chat"
        assert credential.api_base == "https://llm.example.com/v1"
        assert credential.api_key == "sk-platform-test-key"
        assert credential.key_hint == "平台托管"
    finally:
        get_settings.cache_clear()


async def test_resolve_credential_none_without_user_config_or_platform(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PLATFORM_LLM_ENABLED", "false")
    monkeypatch.setenv("PLATFORM_LLM_API_KEY", "")
    monkeypatch.setenv("PLATFORM_LLM_BASE_URL", "")
    monkeypatch.setenv("PLATFORM_LLM_MODEL", "")
    get_settings.cache_clear()
    try:
        async with async_session_factory() as session:
            credential = await resolve_user_llm_credential(session, user_id=uuid4())
        assert credential is None
    finally:
        get_settings.cache_clear()
