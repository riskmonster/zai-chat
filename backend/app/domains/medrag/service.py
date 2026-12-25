"""Med-rag corpus service: scan, ingest, stats, search orchestration."""

from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models.medrag import RagChunk, RagDocument
from app.domains.medrag import catalog, chunking, ingest, retrieval
from app.domains.medrag.chunking import PageBlock

logger = logging.getLogger(__name__)

# PDF text extraction can emit NUL/control bytes that Postgres text rejects.
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _clean_text(text: str) -> str:
    return _CONTROL_CHARS_RE.sub("", text)


@dataclass(frozen=True, slots=True)
class ScanSummary:
    discovered: int
    created: int
    refreshed: int
    unchanged: int


async def sync_catalog(session: AsyncSession) -> ScanSummary:
    """Upsert rag_documents rows from the on-disk corpus scan.

    Files whose hash changed are marked ``stale`` for re-ingestion; vanished
    files keep their rows (chunks remain searchable) but are logged.
    """
    specs = await asyncio.to_thread(catalog.scan_corpus)
    now = datetime.now(UTC)
    created = refreshed = unchanged = 0
    seen_paths: set[str] = set()
    for spec in specs:
        seen_paths.add(spec.corpus_path)
        digest = await asyncio.to_thread(catalog.content_hash, spec.abs_path)
        existing = await session.scalar(
            select(RagDocument).where(RagDocument.corpus_path == spec.corpus_path)
        )
        if existing is None:
            session.add(
                RagDocument(
                    corpus_path=spec.corpus_path,
                    discipline=spec.discipline,
                    lang=spec.lang,
                    kind=spec.kind,
                    book_title=spec.book_title,
                    edition=spec.edition,
                    semester=spec.semester,
                    course=spec.course,
                    source_url=spec.source_url,
                    license=spec.license,
                    status="pending",
                    content_hash=digest,
                )
            )
            created += 1
            continue
        changed = existing.content_hash != digest
        existing.discipline = spec.discipline
        existing.lang = spec.lang
        existing.kind = spec.kind
        existing.book_title = spec.book_title
        existing.edition = spec.edition
        existing.semester = spec.semester
        existing.course = spec.course
        existing.source_url = spec.source_url
        existing.license = spec.license
        if changed:
            existing.content_hash = digest
            if existing.status == "embedded":
                existing.status = "stale"
            elif existing.status == "failed":
                existing.status = "pending"
                existing.error = None
            refreshed += 1
        else:
            unchanged += 1
        existing.updated_at = now
    await session.commit()
    return ScanSummary(
        discovered=len(specs), created=created, refreshed=refreshed, unchanged=unchanged
    )


async def ingest_document(session: AsyncSession, document: RagDocument) -> int:
    """Parse + chunk one document, replacing its chunks atomically.

    Returns the number of chunks written. Idempotent: the whole document is
    re-parsed and its chunks replaced in one transaction.
    """
    settings = get_settings()
    abs_path = catalog.corpus_root() / document.corpus_path
    if not abs_path.is_file():
        document.status = "failed"
        document.error = "file missing"
        document.updated_at = datetime.now(UTC)
        await session.commit()
        return 0

    try:
        blocks: list[PageBlock] = await asyncio.to_thread(ingest.parse_file, abs_path)
    except Exception as error:
        document.status = "failed"
        document.error = _clean_text(f"parse error: {error}")[:2000]
        document.updated_at = datetime.now(UTC)
        await session.commit()
        return 0

    useful = sum(len(block.text.strip()) for block in blocks)
    if useful < 20:
        document.status = "failed"
        document.error = "no extractable text (scanned PDF needs OCR)"
        document.updated_at = datetime.now(UTC)
        await session.commit()
        return 0

    meta = {
        "corpus_path": document.corpus_path,
        "source_url": document.source_url,
        "license": document.license,
        "edition": document.edition,
        "semester": document.semester,
        "course": document.course,
    }
    drafts = await asyncio.to_thread(
        chunking.chunk_blocks,
        blocks,
        chunk_chars=settings.medrag_chunk_chars,
        meta=meta,
    )

    await session.execute(
        delete(RagChunk).where(RagChunk.document_id == document.id)
    )
    session.add_all(
        RagChunk(
            document_id=document.id,
            chunk_no=index,
            book_title=document.book_title,
            discipline=document.discipline,
            lang=document.lang,
            kind=document.kind,
            parent_path=_clean_text(draft.parent_path)[:512],
            page_no=draft.page_no,
            chunk_kind=draft.chunk_kind[:16],
            content=_clean_text(draft.content),
            meta={k: v for k, v in draft.meta.items() if v is not None},
        )
        for index, draft in enumerate(drafts, start=1)
    )
    now = datetime.now(UTC)
    document.status = "embedded"
    document.error = None
    document.page_count = len(blocks)
    document.char_count = useful
    document.parsed_at = now
    document.embedded_at = now
    document.updated_at = now
    await session.commit()
    return len(drafts)


async def ingest_pending(
    session: AsyncSession,
    *,
    limit: int | None = None,
    only_paths: list[str] | None = None,
    include_failed: bool = False,
) -> dict[str, int]:
    """Ingest documents in pending/stale state.

    ``failed`` documents are excluded by default: parse failures are usually
    deterministic (e.g. scanned PDFs without OCR), so auto-retrying them on
    every sweep would loop forever. Pass ``include_failed=True`` for an
    explicit retry, or let ``sync_catalog`` reset them to ``pending`` when
    the underlying file changes.
    """
    statuses = ("pending", "stale", "failed") if include_failed else ("pending", "stale")
    query = select(RagDocument).where(RagDocument.status.in_(statuses))
    if only_paths:
        query = query.where(RagDocument.corpus_path.in_(only_paths))
    query = query.order_by(RagDocument.corpus_path)
    if limit is not None:
        query = query.limit(limit)
    documents = list((await session.execute(query)).scalars().all())

    done = failed = chunks_total = 0
    for document in documents:
        # Refresh session state per document; the session keeps identity map.
        count = await ingest_document(session, document)
        if document.status == "embedded":
            done += 1
            chunks_total += count
        else:
            failed += 1
    return {"ingested": done, "failed": failed, "chunks": chunks_total}


async def list_documents(
    session: AsyncSession,
    *,
    discipline: str | None = None,
    status: str | None = None,
    kind: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[RagDocument]:
    query = select(RagDocument).order_by(RagDocument.corpus_path)
    if discipline:
        query = query.where(RagDocument.discipline == discipline)
    if status:
        query = query.where(RagDocument.status == status)
    if kind:
        query = query.where(RagDocument.kind == kind)
    query = query.limit(min(limit, 1000)).offset(max(offset, 0))
    return list((await session.execute(query)).scalars().all())


async def corpus_stats(session: AsyncSession) -> dict[str, object]:
    doc_total = await session.scalar(select(func.count(RagDocument.id))) or 0
    chunk_total = await session.scalar(select(func.count(RagChunk.id))) or 0
    by_status = (
        await session.execute(
            select(RagDocument.status, func.count()).group_by(RagDocument.status)
        )
    ).all()
    by_kind = (
        await session.execute(
            select(RagChunk.kind, func.count()).group_by(RagChunk.kind)
        )
    ).all()
    by_lang = (
        await session.execute(
            select(RagChunk.lang, func.count()).group_by(RagChunk.lang)
        )
    ).all()
    by_discipline = (
        await session.execute(
            select(RagChunk.discipline, func.count())
            .group_by(RagChunk.discipline)
            .order_by(func.count().desc())
        )
    ).all()
    return {
        "documents": doc_total,
        "chunks": chunk_total,
        "documentsByStatus": {str(s): int(c) for s, c in by_status},
        "chunksByKind": {str(k): int(c) for k, c in by_kind},
        "chunksByLang": {str(lang): int(c) for lang, c in by_lang},
        "chunksByDiscipline": {str(d): int(c) for d, c in by_discipline},
    }


async def search_chunks(
    session: AsyncSession,
    query: str,
    *,
    discipline: str | None = None,
    lang: str | None = None,
    kind: str | None = None,
    title: str | None = None,
    top_k: int = retrieval.DEFAULT_TOP_K,
) -> list[retrieval.ScoredChunk]:
    return await retrieval.search(
        session,
        query,
        discipline=discipline,
        lang=lang,
        kind=kind,
        title=title,
        top_k=top_k,
    )
