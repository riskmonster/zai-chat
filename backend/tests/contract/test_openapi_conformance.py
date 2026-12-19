"""Contract tests: API responses conform to docs/api/openapi.yaml."""

from uuid import uuid4

import httpx
import pytest

from app.domains.audio import transcription
from tests.contract.openapi_spec import load_spec, response_schema, validate
from tests.helpers import FAKE_CREDENTIAL, cleanup_user, login

pytestmark = pytest.mark.contract


async def test_wx_login_response_matches_openapi(client: httpx.AsyncClient) -> None:
    spec = load_spec()
    schema = response_schema(spec, "/api/v1/auth/wx-login", "post", "200")

    response = await client.post(
        "/api/v1/auth/wx-login",
        json={"code": f"code:test-{uuid4().hex}", "privacyVersion": "2026-11"},
    )
    assert response.status_code == 200, response.text
    errors = validate(response.json(), schema, spec)
    assert errors == [], "\n".join(errors)


async def test_skills_catalog_response_matches_openapi(
    client: httpx.AsyncClient,
) -> None:
    spec = load_spec()
    schema = response_schema(spec, "/api/v1/skills", "get", "200")

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        response = await client.get("/api/v1/skills", headers=headers)
        assert response.status_code == 200, response.text
        errors = validate(response.json(), schema, spec)
        assert errors == [], "\n".join(errors)
    finally:
        await cleanup_user(openid)


async def test_send_message_response_matches_openapi(client: httpx.AsyncClient) -> None:
    spec = load_spec()
    schema = response_schema(
        spec,
        "/api/v1/conversations/{conversationId}/messages",
        "post",
        "201",
    )

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]
        response = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "你好"},
                "stream": True,
            },
        )
        assert response.status_code == 201, response.text
        errors = validate(response.json(), schema, spec)
        assert errors == [], "\n".join(errors)
    finally:
        await cleanup_user(openid)


async def test_audio_transcription_response_matches_openapi(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = load_spec()
    schema = response_schema(spec, "/api/v1/audio/transcriptions", "post", "200")

    async def fake_transcribe(
        credential: object,
        *,
        model: str,
        audio: bytes,
        filename: str,
        content_type: str,
        timeout_seconds: float,
    ) -> str:
        _ = credential
        _ = model
        _ = audio
        _ = filename
        _ = content_type
        _ = timeout_seconds
        return "今天天气怎么样"

    monkeypatch.setattr(
        transcription,
        "platform_default_credential",
        lambda: FAKE_CREDENTIAL,
    )
    monkeypatch.setattr(transcription, "transcribe_audio", fake_transcribe)

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        response = await client.post(
            "/api/v1/audio/transcriptions",
            headers=headers,
            files={"file": ("voice.mp3", b"fake-audio", "audio/mpeg")},
            data={"filename": "voice.mp3"},
        )
        assert response.status_code == 200, response.text
        errors = validate(response.json(), schema, spec)
        assert errors == [], "\n".join(errors)
    finally:
        await cleanup_user(openid)


async def test_auth_refresh_response_matches_openapi(client: httpx.AsyncClient) -> None:
    spec = load_spec()
    schema = response_schema(spec, "/api/v1/auth/refresh", "post", "200")

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refreshToken": auth["refreshToken"]},
        )
        assert response.status_code == 200, response.text
        errors = validate(response.json(), schema, spec)
        assert errors == [], "\n".join(errors)
    finally:
        await cleanup_user(openid)


async def test_current_user_response_matches_openapi(client: httpx.AsyncClient) -> None:
    spec = load_spec()
    schema = response_schema(spec, "/api/v1/users/me", "get", "200")

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        response = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {auth['accessToken']}"},
        )
        assert response.status_code == 200, response.text
        errors = validate(response.json(), schema, spec)
        assert errors == [], "\n".join(errors)
    finally:
        await cleanup_user(openid)


async def test_about_response_matches_openapi(client: httpx.AsyncClient) -> None:
    spec = load_spec()
    schema = response_schema(spec, "/api/v1/about", "get", "200")

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        response = await client.get(
            "/api/v1/about",
            headers={"Authorization": f"Bearer {auth['accessToken']}"},
        )
        assert response.status_code == 200, response.text
        errors = validate(response.json(), schema, spec)
        assert errors == [], "\n".join(errors)
    finally:
        await cleanup_user(openid)
