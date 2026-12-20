"""Attachment-driven document translation: upload -> send -> job -> SSE -> download."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime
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
from tests.helpers import cleanup_user, login, parse_sse_events

pytestmark = pytest.mark.integration


@pytest_asyncio.fixture(autouse=True)
async def _open_task_app() -> AsyncIterator[None]:
    await task_app.open_async()
    yield
    await task_app.close_async()


@pytest.fixture()
def file_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = tmp_path / "files"
    monkeypatch.setattr(get_settings(), "file_storage_dir", str(target))
    return target


@pytest.fixture()
def translation_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = tmp_path / "translations"
    monkeypatch.setattr(get_settings(), "translation_storage_dir", str(target))
    return target


def _pdf_bytes(pages: int = 1) -> bytes:
    document = cast(Any, pymupdf.open())
    for index in range(pages):
        page = document.new_page()
        page.insert_text(
            (72, 72),
            f"糖尿病の診断基準と治療方針 第{index + 1}章",
            fontsize=12,
            fontname="japan",
        )
    data = document.tobytes()
    document.close()
    return cast(bytes, data)


async def _upload_pdf(
    client: httpx.AsyncClient, headers: dict[str, str], name: str = "paper.pdf"
) -> str:
    response = await client.post(
        "/api/v1/files/upload",
        headers=headers,
        files={"file": (name, _pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 201, response.text
    return str(response.json()["data"]["id"])


async def test_upload_download_roundtrip(
    client: httpx.AsyncClient, file_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        file_id = await _upload_pdf(client, headers)
        assert (file_storage / file_id / "paper.pdf").is_file()

        download = await client.get(
            f"/api/v1/files/{file_id}/download", headers=headers
        )
        assert download.status_code == 200, download.text
        assert download.content.startswith(b"%PDF")
        assert "attachment" in download.headers["content-disposition"]

        other = await login(client, f"test-{uuid4().hex}")
        other_headers = {"Authorization": f"Bearer {other['accessToken']}"}
        denied = await client.get(
            f"/api/v1/files/{file_id}/download", headers=other_headers
        )
        assert denied.status_code == 404
    finally:
        await cleanup_user(openid)


async def test_send_translation_keyword_creates_bound_jobs(
    client: httpx.AsyncClient,
    file_storage: Path,
    translation_storage: Path,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        user_id = auth["user"]["id"]
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        file_id = await _upload_pdf(client, headers)
        client_message_id = str(uuid4())

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": client_message_id,
                "content": {"type": "text", "text": "中译日"},
                "stream": True,
                "attachmentIds": [file_id],
            },
        )
        assert accepted.status_code == 201, accepted.text
        data = accepted.json()["data"]
        assert data["runId"] is None
        jobs = data["translationJobs"]
        assert len(jobs) == 1
        job_id = jobs[0]["jobId"]
        assert jobs[0]["status"] == "queued"
        assert jobs[0]["fileId"] == file_id

        # Job row carries the message/conversation/file bindings.
        async with async_session_factory() as session:
            job = await session.get(TranslationJob, UUID(job_id))
            assert job is not None
            assert str(job.message_id) == data["assistantMessageId"]
            assert str(job.conversation_id) == user_id
            assert str(job.file_id) == file_id
            assert (translation_storage / job_id / "source.pdf").is_file()

        # Assistant message persisted as a translation_jobs card.
        page = await client.get(
            f"/api/v1/conversations/{user_id}/messages", headers=headers
        )
        items = page.json()["data"]["items"]
        assert [item["role"] for item in items] == ["user", "assistant"]
        user_content = items[0]["content"]
        assert user_content["attachments"][0]["fileId"] == file_id
        assistant_content = items[1]["content"]
        assert assistant_content["type"] == "translation_jobs"
        assert assistant_content["result"]["jobs"][0]["jobId"] == job_id
        assert items[1]["status"] == "streaming"

        # Idempotent replay returns the same messages without new jobs.
        replay = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": client_message_id,
                "content": {"type": "text", "text": "中译日"},
                "stream": True,
                "attachmentIds": [file_id],
            },
        )
        assert replay.status_code == 200, replay.text
        replay_data = replay.json()["data"]
        assert replay_data["assistantMessageId"] == data["assistantMessageId"]
        assert [j["jobId"] for j in replay_data["translationJobs"]] == [job_id]
    finally:
        await cleanup_user(openid)


async def test_send_with_attachment_but_no_intent_uses_run_pipeline(
    client: httpx.AsyncClient, file_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        user_id = auth["user"]["id"]
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        file_id = await _upload_pdf(client, headers)

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "这篇论文讲了什么"},
                "stream": True,
                "attachmentIds": [file_id],
            },
        )
        assert accepted.status_code == 201, accepted.text
        data = accepted.json()["data"]
        assert data["runId"] is not None
        assert data.get("translationJobs") is None

        page = await client.get(
            f"/api/v1/conversations/{user_id}/messages", headers=headers
        )
        items = page.json()["data"]["items"]
        assert items[0]["content"]["attachments"][0]["fileId"] == file_id
    finally:
        await cleanup_user(openid)


async def test_job_events_sse_streams_queued_event(
    client: httpx.AsyncClient,
    file_storage: Path,
    translation_storage: Path,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        user_id = auth["user"]["id"]
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        file_id = await _upload_pdf(client, headers)

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "中译日"},
                "stream": True,
                "attachmentIds": [file_id],
            },
        )
        job_id = accepted.json()["data"]["translationJobs"][0]["jobId"]

        # ASGITransport does not deliver a streaming response until the body
        # completes, so drive the job to a terminal status first (mirroring
        # test_runs.py, where runs finish before the stream is opened). The
        # channel then replays the queued event and closes.
        async with async_session_factory() as session:
            job = await session.get(TranslationJob, UUID(job_id))
            assert job is not None
            job.status = "completed"
            job.completed_at = datetime.now(UTC)
            await session.commit()

        async with client.stream(
            "GET", f"/api/v1/translations/{job_id}/events", headers=headers
        ) as stream:
            assert stream.status_code == 200
            assert stream.headers["content-type"].startswith("text/event-stream")
            body = (await stream.aread()).decode()
        events = parse_sse_events(body)
        assert events, "expected at least the queued job event"
        first = events[0]
        assert first["type"] == "job"
        assert first["jobId"] == job_id
        assert first["data"]["status"] == "queued"
        assert first["sequence"] >= 1

        # Ownership: another user cannot open the stream.
        other = await login(client, f"test-{uuid4().hex}")
        other_headers = {"Authorization": f"Bearer {other['accessToken']}"}
        denied = await client.get(
            f"/api/v1/translations/{job_id}/events", headers=other_headers
        )
        assert denied.status_code == 404
    finally:
        await cleanup_user(openid)


async def test_unsupported_direction_returns_deterministic_notice(
    client: httpx.AsyncClient, file_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        user_id = auth["user"]["id"]
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        file_id = await _upload_pdf(client, headers)

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "中译英"},
                "stream": True,
                "attachmentIds": [file_id],
            },
        )
        assert accepted.status_code == 201, accepted.text
        data = accepted.json()["data"]
        assert data["runId"] is None
        assert not data.get("translationJobs")

        page = await client.get(
            f"/api/v1/conversations/{user_id}/messages", headers=headers
        )
        items = page.json()["data"]["items"]
        assert [item["role"] for item in items] == ["user", "assistant"]
        assistant = items[1]
        assert assistant["status"] == "completed"
        assert assistant["content"]["type"] == "markdown"
        text = assistant["content"]["result"]["text"]
        assert "仅支持" in text and "中文" in text and "日文" in text
        assert items[0]["content"]["attachments"][0]["fileId"] == file_id
    finally:
        await cleanup_user(openid)


async def test_explicit_non_japanese_target_param_returns_notice(
    client: httpx.AsyncClient, file_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        user_id = auth["user"]["id"]
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        file_id = await _upload_pdf(client, headers)

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "翻译这篇论文"},
                "stream": True,
                "skillId": "translate",
                "params": {"target_lang": "English"},
                "attachmentIds": [file_id],
            },
        )
        assert accepted.status_code == 201, accepted.text
        data = accepted.json()["data"]
        assert data["runId"] is None
        assert not data.get("translationJobs")
    finally:
        await cleanup_user(openid)


async def test_carried_attachments_dispatch_job_on_followup(
    client: httpx.AsyncClient,
    file_storage: Path,
    translation_storage: Path,
) -> None:
    """Collect-form style follow-up: no attachmentIds on the second message,
    attachments are inherited one hop from the previous user message."""
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        user_id = auth["user"]["id"]
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        file_id = await _upload_pdf(client, headers)

        first = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "翻译这篇论文"},
                "stream": True,
                "attachmentIds": [file_id],
            },
        )
        assert first.status_code == 201, first.text
        assert first.json()["data"]["runId"] is not None

        # Follow-up without attachmentIds inherits the PDF and dispatches.
        second = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "中译日"},
                "stream": True,
            },
        )
        assert second.status_code == 201, second.text
        data = second.json()["data"]
        assert data["runId"] is None
        jobs = data["translationJobs"]
        assert len(jobs) == 1
        assert jobs[0]["fileId"] == file_id

        page = await client.get(
            f"/api/v1/conversations/{user_id}/messages", headers=headers
        )
        items = page.json()["data"]["items"]
        user_msg = items[-2]
        carried = user_msg["content"]["attachments"][0]
        assert carried["fileId"] == file_id
        assert carried.get("carried") is True

        # Inheritance is one-hop: the next message sees only carried
        # attachments, so nothing is inherited again and the run path is used.
        third = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "中译日"},
                "stream": True,
            },
        )
        assert third.status_code == 201, third.text
        third_data = third.json()["data"]
        assert third_data["runId"] is not None
        assert not third_data.get("translationJobs")
    finally:
        await cleanup_user(openid)


async def test_upload_rejects_unsupported_and_empty(
    client: httpx.AsyncClient, file_storage: Path
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        bad = await client.post(
            "/api/v1/files/upload",
            headers=headers,
            files={"file": ("evil.exe", b"MZ", "application/octet-stream")},
        )
        assert bad.status_code == 400
        empty = await client.post(
            "/api/v1/files/upload",
            headers=headers,
            files={"file": ("empty.pdf", b"", "application/pdf")},
        )
        assert empty.status_code == 400
    finally:
        await cleanup_user(openid)
