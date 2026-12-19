"""语音转写接口的集成测试: multipart 上传, 转写, envelope。"""

from collections.abc import AsyncIterator
from uuid import uuid4

import httpx
import pytest

from app.domains.audio import transcription
from tests.helpers import FAKE_CREDENTIAL, cleanup_user, login

pytestmark = pytest.mark.integration

AUDIO_BYTES = b"ID3\x04\x00\x00fake-mp3-payload"


@pytest.fixture
async def transcribe_stub(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[list[bytes]]:
    received: list[bytes] = []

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
        _ = filename
        _ = content_type
        _ = timeout_seconds
        received.append(audio)
        return "今天天气怎么样"

    monkeypatch.setattr(
        transcription,
        "platform_default_credential",
        lambda: FAKE_CREDENTIAL,
    )
    monkeypatch.setattr(transcription, "transcribe_audio", fake_transcribe)
    yield received


async def _login_headers(client: httpx.AsyncClient, openid: str) -> dict[str, str]:
    auth = await login(client, openid)
    return {"Authorization": f"Bearer {auth['accessToken']}"}


async def test_transcribe_audio_returns_text(
    client: httpx.AsyncClient,
    transcribe_stub: list[bytes],
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/audio/transcriptions",
            headers=headers,
            files={"file": ("voice.mp3", AUDIO_BYTES, "audio/mpeg")},
            data={"filename": "voice.mp3"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["code"] == 0
        assert body["data"] == {"text": "今天天气怎么样"}
        assert transcribe_stub == [AUDIO_BYTES]
    finally:
        await cleanup_user(openid)


async def test_transcribe_audio_requires_auth(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/audio/transcriptions",
        files={"file": ("voice.mp3", AUDIO_BYTES, "audio/mpeg")},
    )
    assert response.status_code == 401


async def test_transcribe_audio_rejects_unsupported_format(
    client: httpx.AsyncClient,
    transcribe_stub: list[bytes],
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/audio/transcriptions",
            headers=headers,
            files={"file": ("notes.txt", b"hello", "text/plain")},
            data={"filename": "notes.txt"},
        )
        assert response.status_code == 400
        assert response.json()["code"] == "AUDIO_FORMAT_UNSUPPORTED"
        assert transcribe_stub == []
    finally:
        await cleanup_user(openid)


async def test_transcribe_audio_rejects_empty_file(
    client: httpx.AsyncClient,
    transcribe_stub: list[bytes],
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/audio/transcriptions",
            headers=headers,
            files={"file": ("voice.mp3", b"", "audio/mpeg")},
            data={"filename": "voice.mp3"},
        )
        assert response.status_code == 400
        assert response.json()["code"] == "AUDIO_EMPTY"
    finally:
        await cleanup_user(openid)


async def test_transcribe_audio_without_platform_credential(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(transcription, "platform_default_credential", lambda: None)
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/audio/transcriptions",
            headers=headers,
            files={"file": ("voice.mp3", AUDIO_BYTES, "audio/mpeg")},
            data={"filename": "voice.mp3"},
        )
        assert response.status_code == 400
        assert response.json()["code"] == "MODEL_NOT_CONFIGURED"
    finally:
        await cleanup_user(openid)
