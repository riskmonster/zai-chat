"""Integration tests for translation job endpoints.

Jobs are created via ``POST /api/v1/translations/upload`` (direct upload) or
``service.create_translation_job`` for pipeline-level tests.
"""

import asyncio
import tempfile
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
from app.domains.translation import service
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


async def _login(
    client: httpx.AsyncClient, openid: str
) -> tuple[dict[str, str], UUID]:
    auth = await login(client, openid)
    return {"Authorization": f"Bearer {auth['accessToken']}"}, UUID(
        auth["user"]["id"]
    )


async def _create_job(
    user_id: UUID,
    *,
    filename: str = "doc.pdf",
    pages: int = 2,
    doc_type: str = "paper",
) -> TranslationJob:
    with tempfile.NamedTemporaryFile(
        prefix="test-job-", suffix=".pdf", delete=False
    ) as tmp:
        tmp.write(_pdf_bytes(pages))
        tmp_path = Path(tmp.name)
    try:
        async with async_session_factory() as session:
            return await service.create_translation_job(
                session,
                user_id=user_id,
                filename=filename,
                source_path=tmp_path,
                doc_type=doc_type,
                request_id="test-request",
            )
    finally:
        await asyncio.to_thread(tmp_path.unlink, missing_ok=True)


async def test_get_translation_job_lists_pages(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers, user_id = await _login(client, openid)
        job = await _create_job(user_id, pages=3)

        detail = await client.get(
            f"/api/v1/translations/{job.id}", headers=headers
        )
        assert detail.status_code == 200, detail.text
        data = detail.json()["data"]
        assert data["pageCount"] == 3
        assert data["docType"] == "paper"
        assert len(data["pages"]) == 3
        assert [p["pageNo"] for p in data["pages"]] == [1, 2, 3]
        assert all(p["status"] == "pending" for p in data["pages"])

        page = await client.get(
            f"/api/v1/translations/{job.id}/pages/2", headers=headers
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
        _, owner_id = await _login(client, owner)
        other_headers, _ = await _login(client, other)
        job = await _create_job(owner_id)

        response = await client.get(
            f"/api/v1/translations/{job.id}", headers=other_headers
        )
        assert response.status_code == 404
    finally:
        await cleanup_user(owner)
        await cleanup_user(other)


async def test_translation_artifact_download(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers, user_id = await _login(client, openid)
        job = await _create_job(user_id, filename="paper.pdf")

        missing = await client.get(
            f"/api/v1/translations/{job.id}/artifact", headers=headers
        )
        assert missing.status_code == 404

        artifact_path = f"{job.id}/result.docx"
        target = translation_storage / str(job.id) / "result.docx"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"docx-bytes")
        async with async_session_factory() as session, session.begin():
            stored = await session.get(TranslationJob, job.id)
            assert stored is not None
            stored.artifact_path = artifact_path

        response = await client.get(
            f"/api/v1/translations/{job.id}/artifact", headers=headers
        )
        assert response.status_code == 200, response.text
        assert response.content == b"docx-bytes"
        assert "wordprocessingml" in response.headers["content-type"]
        assert "attachment" in response.headers["content-disposition"]
        assert "paper_%E8%AF%91%E6%96%87.docx" in response.headers[
            "content-disposition"
        ]
    finally:
        await cleanup_user(openid)


async def test_cancel_translation_job_sets_flag_idempotently(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers, user_id = await _login(client, openid)
        job = await _create_job(user_id)

        cancelled = await client.post(
            f"/api/v1/translations/{job.id}/cancel", headers=headers
        )
        assert cancelled.status_code == 200, cancelled.text
        data = cancelled.json()["data"]
        assert data["cancelRequested"] is True
        assert data["status"] == "queued"

        again = await client.post(
            f"/api/v1/translations/{job.id}/cancel", headers=headers
        )
        assert again.status_code == 200, again.text
        assert again.json()["data"]["cancelRequested"] is True

        detail = await client.get(
            f"/api/v1/translations/{job.id}", headers=headers
        )
        assert detail.json()["data"]["cancelRequested"] is True
    finally:
        await cleanup_user(openid)


async def test_cancel_translation_job_not_found(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers, _ = await _login(client, openid)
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


async def test_translation_endpoints_require_auth(
    client: httpx.AsyncClient,
) -> None:
    job_id = uuid4()
    detail = await client.get(f"/api/v1/translations/{job_id}")
    assert detail.status_code == 401
    page = await client.get(f"/api/v1/translations/{job_id}/pages/1")
    assert page.status_code == 401
    artifact = await client.get(f"/api/v1/translations/{job_id}/artifact")
    assert artifact.status_code == 401


async def test_upload_translation_document_creates_job(
    client: httpx.AsyncClient, translation_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        headers, _ = await _login(client, openid)
        response = await client.post(
            "/api/v1/translations/upload",
            headers=headers,
            files={"file": ("paper.pdf", _pdf_bytes(2), "application/pdf")},
            data={"docType": "paper"},
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["filename"] == "paper.pdf"
        assert data["docType"] == "paper"
        assert data["status"] in {"queued", "scanning"}

        unsupported = await client.post(
            "/api/v1/translations/upload",
            headers=headers,
            files={"file": ("notes.txt", b"text", "text/plain")},
        )
        assert unsupported.status_code == 400
    finally:
        await cleanup_user(openid)


async def test_removed_legacy_endpoints_return_404(
    client: httpx.AsyncClient,
) -> None:
    """Legacy upload/parse endpoints are gone; the routes must 404."""
    openid = f"test-{uuid4().hex}"
    try:
        headers, _ = await _login(client, openid)
        created = await client.post(
            "/api/v1/translations",
            headers=headers,
            files={"file": ("a.pdf", _pdf_bytes(), "application/pdf")},
        )
        assert created.status_code == 404
        listing = await client.get("/api/v1/translations", headers=headers)
        assert listing.status_code == 404
        parsed = await client.post(
            "/api/v1/files/parse",
            headers=headers,
            files={"file": ("a.txt", b"text", "text/plain")},
        )
        assert parsed.status_code == 404
    finally:
        await cleanup_user(openid)
