"""Integration: med-rag catalog/search API over a seeded test corpus."""

from collections.abc import AsyncIterator
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import delete

from app.db.models.medrag import RagChunk, RagDocument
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


async def _seed_corpus() -> tuple[str, str]:
    document = RagDocument(
        corpus_path=f"test/{uuid4().hex}.pdf",
        discipline="内科学",
        lang="ja",
        kind="guideline",
        book_title="高血圧治療ガイドライン",
        status="embedded",
        char_count=120,
    )
    async with async_session_factory() as session, session.begin():
        session.add(document)
        await session.flush()
        session.add(
            RagChunk(
                document_id=document.id,
                chunk_no=0,
                book_title=document.book_title,
                discipline=document.discipline,
                lang=document.lang,
                kind=document.kind,
                parent_path="第2章 治療",
                page_no=12,
                content=(
                    "高血圧の治療では、まず生活習慣の修正を行い、"
                    "降圧薬としてカルシウム拮抗薬やARBを選択する。"
                    "目標血圧は130/80 mmHg未満とする。"
                ),
                meta={"corpus_path": document.corpus_path},
            )
        )
        session.add(
            RagChunk(
                document_id=document.id,
                chunk_no=1,
                book_title=document.book_title,
                discipline=document.discipline,
                lang=document.lang,
                kind=document.kind,
                content="糖尿病の診断基準は空腹時血糖126 mg/dL以上である。",
            )
        )
    return str(document.id), document.corpus_path


async def _cleanup_corpus(corpus_path: str) -> None:
    async with async_session_factory() as session, session.begin():
        await session.execute(
            delete(RagDocument).where(RagDocument.corpus_path == corpus_path)
        )


async def test_medrag_stats_documents_and_search(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    document_id, corpus_path = await _seed_corpus()
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        stats = await client.get("/api/v1/medrag/stats", headers=headers)
        assert stats.status_code == 200, stats.text
        data = stats.json()["data"]
        assert data["documentsByStatus"]["embedded"] >= 1
        assert data["chunks"] >= 2

        documents = await client.get(
            "/api/v1/medrag/documents",
            headers=headers,
            params={"discipline": "内科学", "status": "embedded"},
        )
        assert documents.status_code == 200, documents.text
        items = documents.json()["data"]
        assert any(item["id"] == document_id for item in items)

        search = await client.get(
            "/api/v1/medrag/search",
            headers=headers,
            params={"q": "高血圧 治療 降圧薬", "lang": "ja", "top_k": 5},
        )
        assert search.status_code == 200, search.text
        hits = search.json()["data"]
        assert hits, "expected at least one BM25 hit"
        top = hits[0]
        assert top["documentId"] == document_id
        assert top["citation"]
        assert top["pageNo"] == 12
        assert top["score"] > 0

        filtered = await client.get(
            "/api/v1/medrag/search",
            headers=headers,
            params={"q": "高血圧 治療 降圧薬", "lang": "zh"},
        )
        assert filtered.status_code == 200, filtered.text
        assert all(hit["lang"] == "zh" for hit in filtered.json()["data"])
    finally:
        await _cleanup_corpus(corpus_path)
        await cleanup_user(openid)


async def test_medrag_ingest_enqueue(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        response = await client.post("/api/v1/medrag/ingest", headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["data"]["enqueued"] is True
    finally:
        await cleanup_user(openid)


async def test_medrag_requires_auth(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/medrag/stats")
    assert response.status_code in (401, 403)
