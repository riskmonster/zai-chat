"""文件解析/导出接口的集成测试: multipart 上传、envelope、附件下载。"""

from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import select

from app.capabilities.llm import UserLlmCredential
from app.core.config import get_settings
from app.db.models.file import File
from app.db.session import async_session_factory
from tests.helpers import LAST_LLM_MESSAGES, cleanup_user, login

pytestmark = pytest.mark.integration

TXT_BYTES = "第一段内容。\n\n第二段内容。".encode()


async def _login_headers(client: httpx.AsyncClient, openid: str) -> dict[str, str]:
    auth = await login(client, openid)
    return {"Authorization": f"Bearer {auth['accessToken']}"}


async def test_parse_text_file_returns_envelope(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/files/parse",
            headers=headers,
            files={"file": ("paper.txt", TXT_BYTES, "text/plain")},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["data"]["fileName"] == "paper.txt"
        assert body["data"]["charCount"] == len("第一段内容。\n\n第二段内容。")
        assert "第一段内容" in body["data"]["text"]
    finally:
        await cleanup_user(openid)


async def test_parse_rejects_unsupported_format(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/files/parse",
            headers=headers,
            files={"file": ("a.exe", b"MZ", "application/octet-stream")},
        )
        assert response.status_code == 400
        assert response.json()["code"] == "FILE_FORMAT_UNSUPPORTED"
    finally:
        await cleanup_user(openid)


async def test_parse_image_transcribes_via_vision(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.api.v1.files.router as files_router

    credential = UserLlmCredential(
        provider="platform", model="m", api_base="http://x", api_key="k", key_hint="h"
    )
    seen: dict[str, Any] = {}

    async def fake_transcribe(
        image: bytes, media_type: str, cred: Any, **kwargs: Any
    ) -> str:
        seen["media_type"] = media_type
        seen["image"] = image
        return "转录出的文本内容"

    monkeypatch.setattr(files_router, "platform_default_credential", lambda: credential)
    monkeypatch.setattr(files_router, "transcribe_document_image", fake_transcribe)

    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/files/parse",
            headers=headers,
            files={"file": ("doc.png", b"\x89PNG fake", "image/png")},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["data"]["fileName"] == "doc.png"
        assert body["data"]["text"] == "转录出的文本内容"
        assert seen["media_type"] == "image/png"
        assert seen["image"] == b"\x89PNG fake"
    finally:
        await cleanup_user(openid)


async def test_parse_image_without_model_credential(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import app.api.v1.files.router as files_router

    monkeypatch.setattr(files_router, "platform_default_credential", lambda: None)

    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/files/parse",
            headers=headers,
            files={"file": ("doc.jpg", b"\xff\xd8\xff", "image/jpeg")},
        )
        assert response.status_code == 400
        assert response.json()["code"] == "MODEL_NOT_CONFIGURED"
    finally:
        await cleanup_user(openid)


async def test_message_attachment_text_injected_into_run_prompt(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(get_settings(), "file_storage_dir", str(tmp_path / "files"))
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        upload = await client.post(
            "/api/v1/files/upload",
            headers=headers,
            files={"file": ("paper.txt", TXT_BYTES, "text/plain")},
        )
        assert upload.status_code == 201, upload.text
        file_id = upload.json()["data"]["id"]

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "总结这份文件"},
                "attachmentIds": [file_id],
            },
        )
        assert accepted.status_code == 201, accepted.text

        question = next(
            (m.content for m in reversed(LAST_LLM_MESSAGES) if m.role == "user"), ""
        )
        assert "总结这份文件" in question
        assert "【附件：paper.txt】" in question
        assert "第一段内容" in question

        page = await client.get(
            f"/api/v1/conversations/{user_id}/messages", headers=headers
        )
        items = page.json()["data"]["items"]
        user_item = next(item for item in items if item["role"] == "user")
        assert user_item["content"]["text"] == "总结这份文件"
        assert user_item["content"]["attachments"][0]["fileId"] == file_id
        assert "第一段内容" not in user_item["content"]["text"]

        async with async_session_factory() as session:
            record = await session.execute(
                select(File).where(File.id == UUID(file_id))
            )
            stored = record.scalar_one()
            assert stored.extracted_text is not None
            assert "第一段内容" in stored.extracted_text
    finally:
        await cleanup_user(openid)


async def test_parse_requires_auth(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/files/parse",
        files={"file": ("a.txt", TXT_BYTES, "text/plain")},
    )
    assert response.status_code == 401


async def test_export_docx_returns_attachment(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/files/exports",
            headers=headers,
            json={
                "title": "translation-result",
                "format": "docx",
                "content": "# 译文\n\n这是译文内容。",
            },
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"].startswith(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        assert "attachment" in response.headers["content-disposition"]
        assert response.content[:2] == b"PK"
    finally:
        await cleanup_user(openid)


async def test_export_markdown_returns_text_file(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/files/exports",
            headers=headers,
            json={"title": "notes", "format": "markdown", "content": "# 标题\n\n正文"},
        )
        assert response.status_code == 200, response.text
        assert "text/markdown" in response.headers["content-type"]
        assert "notes.md" in response.headers["content-disposition"]
        assert "# 标题" in response.text
    finally:
        await cleanup_user(openid)
