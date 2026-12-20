"""翻译任务接口的集成测试:上传建任务、状态查询、页详情、鉴权。"""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

import httpx
import pymupdf
import pytest
import pytest_asyncio

from app.core.config import get_settings
from app.db.models.translation import TranslationJob
from app.db.session import async_session_factory
from app.task_queue import task_app
from tests.helpers import cleanup_user, login

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(autouse=True)
async def _open_task_app() -> AsyncIterator[None]:
    # ASGITransport skips the FastAPI lifespan, so open procrastinate here.
    await task_app.open_async()
    yield
    await task_app.close_async()


def _pdf_bytes(pages: int = 2) -> bytes:
    document = cast(Any, pymupdf.open())
    for index in range(pages):
        page = document.new_page()
        page.insert_text(
            (72, 72),
            f"糖尿病の診断基準と治療方針に関する検討 第{index + 1}章",
            fontsize=12,
            fontname="japan",
        )
    data = document.tobytes()
    document.close()
    return cast(bytes, data)


@pytest.fixture()
def translation_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = tmp_path / "translations"
    monkeypatch.setattr(get_settings(), "translation_storage_dir", str(target))
    return target


async def _login_headers(client: httpx.AsyncClient, openid: str) -> dict[str, str]:
    auth = await login(client, openid)
    return {"Authorization": f"Bearer {auth['accessToken']}"}


async def test_create_translation_job_returns_accepted(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/translations",
            headers=headers,
            files={"file": ("paper.pdf", _pdf_bytes(), "application/pdf")},
            data={"docType": "paper"},
        )
        assert response.status_code == 202, response.text
        body = response.json()
        assert body["code"] == 0
        job = body["data"]
        assert job["filename"] == "paper.pdf"
        assert job["pageCount"] == 2
        assert job["status"] == "queued"
        assert job["docType"] == "paper"
        assert job["hasTextLayer"] is True
        assert (translation_storage / job["id"] / "source.pdf").is_file()
    finally:
        await cleanup_user(openid)


async def test_get_translation_job_lists_pages(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        created = await client.post(
            "/api/v1/translations",
            headers=headers,
            files={"file": ("doc.pdf", _pdf_bytes(pages=3), "application/pdf")},
        )
        assert created.status_code == 202, created.text
        job_id = created.json()["data"]["id"]

        detail = await client.get(f"/api/v1/translations/{job_id}", headers=headers)
        assert detail.status_code == 200, detail.text
        data = detail.json()["data"]
        assert data["pageCount"] == 3
        assert len(data["pages"]) == 3
        assert [p["pageNo"] for p in data["pages"]] == [1, 2, 3]
        assert all(p["status"] == "pending" for p in data["pages"])

        page = await client.get(
            f"/api/v1/translations/{job_id}/pages/2", headers=headers
        )
        assert page.status_code == 200, page.text
        assert page.json()["data"]["pageNo"] == 2
    finally:
        await cleanup_user(openid)


async def test_translation_job_isolation_between_users(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    owner = f"test-{uuid4().hex}"
    other = f"test-{uuid4().hex}"
    try:
        owner_headers = await _login_headers(client, owner)
        other_headers = await _login_headers(client, other)
        created = await client.post(
            "/api/v1/translations",
            headers=owner_headers,
            files={"file": ("doc.pdf", _pdf_bytes(), "application/pdf")},
        )
        job_id = created.json()["data"]["id"]

        response = await client.get(
            f"/api/v1/translations/{job_id}", headers=other_headers
        )
        assert response.status_code == 404
    finally:
        await cleanup_user(owner)
        await cleanup_user(other)


async def test_create_translation_rejects_non_pdf(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        response = await client.post(
            "/api/v1/translations",
            headers=headers,
            files={"file": ("a.pdf", b"plain text", "application/pdf")},
        )
        assert response.status_code == 400
        assert response.json()["code"] == "INVALID_PDF"
    finally:
        await cleanup_user(openid)


async def test_translation_artifact_download(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        created = await client.post(
            "/api/v1/translations",
            headers=headers,
            files={"file": ("paper.pdf", _pdf_bytes(), "application/pdf")},
        )
        assert created.status_code == 202, created.text
        job_id = created.json()["data"]["id"]

        missing = await client.get(
            f"/api/v1/translations/{job_id}/artifact", headers=headers
        )
        assert missing.status_code == 404

        artifact_path = f"{job_id}/result.docx"
        target = translation_storage / job_id / "result.docx"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"docx-bytes")
        async with async_session_factory() as session, session.begin():
            job = await session.get(TranslationJob, UUID(job_id))
            assert job is not None
            job.artifact_path = artifact_path

        response = await client.get(
            f"/api/v1/translations/{job_id}/artifact", headers=headers
        )
        assert response.status_code == 200, response.text
        assert response.content == b"docx-bytes"
        assert "wordprocessingml" in response.headers["content-type"]
        assert "attachment" in response.headers["content-disposition"]
    finally:
        await cleanup_user(openid)


async def test_cancel_translation_job_sets_flag_idempotently(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        created = await client.post(
            "/api/v1/translations",
            headers=headers,
            files={"file": ("doc.pdf", _pdf_bytes(), "application/pdf")},
        )
        assert created.status_code == 202, created.text
        job_id = created.json()["data"]["id"]

        cancelled = await client.post(
            f"/api/v1/translations/{job_id}/cancel", headers=headers
        )
        assert cancelled.status_code == 200, cancelled.text
        data = cancelled.json()["data"]
        assert data["cancelRequested"] is True
        assert data["status"] == "queued"

        again = await client.post(
            f"/api/v1/translations/{job_id}/cancel", headers=headers
        )
        assert again.status_code == 200, again.text
        assert again.json()["data"]["cancelRequested"] is True

        detail = await client.get(f"/api/v1/translations/{job_id}", headers=headers)
        assert detail.json()["data"]["cancelRequested"] is True
    finally:
        await cleanup_user(openid)


async def test_cancel_translation_job_not_found(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers = await _login_headers(client, openid)
        missing = await client.post(
            f"/api/v1/translations/{uuid4()}/cancel", headers=headers
        )
        assert missing.status_code == 404
    finally:
        await cleanup_user(openid)


async def test_cancel_translation_job_requires_auth(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post(f"/api/v1/translations/{uuid4()}/cancel")
    assert response.status_code == 401


async def test_translations_require_auth(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/translations",
        files={"file": ("a.pdf", _pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 401
    listing = await client.get("/api/v1/translations")
    assert listing.status_code == 401
