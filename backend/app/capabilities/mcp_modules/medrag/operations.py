"""Med-rag MCP operations: DB-backed query functions for the MCP module.

Each function is a thin async wrapper over ``app.domains.medrag`` services.
The MCP server layer (``server.py``) only adapts signatures and serializes
results; all retrieval logic stays in the domain.
"""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from sqlalchemy import select

from app.db.models.medrag import RagChunk, RagDocument
from app.db.session import async_session_factory
from app.domains.medrag import catalog, retrieval, service
from app.domains.medrag.schemas import MedragDocumentOut

_READABLE_SUFFIXES = {".md", ".txt", ".html", ".htm"}
_MAX_EXCERPT_CHARS = 32 * 1024
_DEFAULT_MAX_CHARS = 6000


def _truncate(text: str, limit: int) -> str:
    return text[:limit] + "…" if len(text) > limit else text


def format_hits_note(
    hits: list[retrieval.ScoredChunk], *, max_chars: int = _DEFAULT_MAX_CHARS
) -> str:
    lines = ["【med-rag 本地知识库命中】"]
    for hit in hits:
        chunk = hit.chunk
        lines.append(
            f"■ {chunk.citation()} [{chunk.lang}/{chunk.kind}/{chunk.discipline}]"
        )
        lines.append(_truncate(chunk.content.strip(), 800))
        lines.append("")
    note = "\n".join(lines).strip()
    if len(note) > max_chars:
        note = note[:max_chars] + "\n…[已截断]"
    return note


def format_hits_markdown(
    hits: list[retrieval.ScoredChunk], *, max_chars: int = _DEFAULT_MAX_CHARS
) -> str:
    """Render hits as standalone markdown for direct (LLM-free) answers."""
    blocks: list[str] = []
    for hit in hits:
        chunk = hit.chunk
        meta = f"{chunk.lang} · {chunk.kind} · {chunk.discipline}"
        blocks.append(
            f"## {chunk.citation()}\n\n*{meta}*\n\n{_truncate(chunk.content.strip(), 1200)}"
        )
    note = "\n\n".join(blocks).strip()
    if len(note) > max_chars:
        note = note[:max_chars] + "\n\n…[已截断]"
    return note


_SEARCH_FORMATS = ("note", "markdown")


async def search(
    query: str,
    *,
    discipline: str | None = None,
    lang: str | None = None,
    kind: str | None = None,
    title: str | None = None,
    top_k: int = retrieval.DEFAULT_TOP_K,
    format: str = "note",
) -> dict[str, object]:
    """BM25 search over the local corpus.

    Returns ``{"note": ..., "param_updates": {...}}`` — ``note`` is the
    prompt-ready hit listing; ``param_updates.textbook`` carries the
    auto-detected book anchor so the orchestrator can persist it as a
    conversation param. Query-mentioned books take precedence over the
    ``title`` filter, so a new book name in the input re-anchors the scope.

    ``format="markdown"`` renders hits as standalone markdown intended to be
    returned to the user verbatim (``direct`` invoke actions); ``"note"``
    keeps the compact prompt-injection listing.
    """
    if format not in _SEARCH_FORMATS:
        raise ValueError(f"unsupported search format: {format!r}")
    async with async_session_factory() as session:
        hits = await service.search_chunks(
            session,
            query,
            discipline=discipline,
            lang=lang,
            kind=kind,
            title=title,
            top_k=top_k,
        )
        anchors = await retrieval.detect_title_anchors(session, query)
    anchor = retrieval.title_anchor_param(query, anchors)
    result: dict[str, object] = {}
    if anchor:
        result["param_updates"] = {"textbook": anchor}
    markdown = format == "markdown"
    if hits:
        note = (
            format_hits_markdown(hits)
            if markdown
            else format_hits_note(hits)
        )
    else:
        note = (
            "本地知识库未命中相关内容，可换个关键词或教材名再试。"
            if markdown
            else "【med-rag】本地知识库无相关命中。"
        )
    if anchors:
        scope = anchor or f"{len(anchors)} 份文档"
        prefix = (
            f"**检索范围**：已按输入自动锚定 {scope}"
            if markdown
            else f"【检索范围】已按输入自动锚定：{scope}"
        )
        note = f"{prefix}\n\n{note}"
    result["note"] = note
    return result


async def read_context(chunk_id: str, *, window: int = 2) -> str:
    """Return the chunks surrounding ``chunk_id`` inside its document."""
    try:
        cid = UUID(chunk_id)
    except (ValueError, AttributeError):
        return "【med-rag】chunk_id 无效。"
    window = max(0, min(window, 10))
    async with async_session_factory() as session:
        anchor = await session.get(RagChunk, cid)
        if anchor is None:
            return "【med-rag】未找到该 chunk。"
        result = await session.execute(
            select(RagChunk)
            .where(
                RagChunk.document_id == anchor.document_id,
                RagChunk.chunk_no >= anchor.chunk_no - window,
                RagChunk.chunk_no <= anchor.chunk_no + window,
            )
            .order_by(RagChunk.chunk_no)
        )
        chunks = list(result.scalars().all())
    if not chunks:
        return "【med-rag】未找到该 chunk。"
    lines = [f"【med-rag 上下文】{chunks[0].citation()}"]
    for chunk in chunks:
        marker = "▶" if chunk.id == cid else " "
        text = chunk.content.strip()
        if len(text) > 1200:
            text = text[:1200] + "…"
        lines.append(f"{marker} {chunk.citation()}\n{text}\n")
    return "\n".join(lines).strip()


async def get_document(
    *,
    document_id: str | None = None,
    corpus_path: str | None = None,
    offset: int = 0,
    limit: int = 20,
) -> dict[str, object]:
    """Document metadata plus a page of its chunks."""
    offset = max(0, offset)
    limit = max(1, min(limit, 50))
    async with async_session_factory() as session:
        if document_id:
            try:
                doc = await session.get(RagDocument, UUID(document_id))
            except (ValueError, AttributeError):
                doc = None
        elif corpus_path:
            doc = await session.scalar(
                select(RagDocument).where(RagDocument.corpus_path == corpus_path)
            )
        else:
            doc = None
        if doc is None:
            return {"found": False}
        result = await session.execute(
            select(RagChunk)
            .where(RagChunk.document_id == doc.id)
            .order_by(RagChunk.chunk_no)
            .offset(offset)
            .limit(limit)
        )
        chunk_rows = list(result.scalars().all())
        chunk_total = await session.scalar(
            select(RagChunk.chunk_no)
            .where(RagChunk.document_id == doc.id)
            .order_by(RagChunk.chunk_no.desc())
            .limit(1)
        )
    meta = MedragDocumentOut.model_validate(doc).model_dump(mode="json", by_alias=True)
    return {
        "found": True,
        "document": meta,
        "totalChunks": int(chunk_total or 0),
        "offset": offset,
        "chunks": [
            {
                "chunkNo": chunk.chunk_no,
                "parentPath": chunk.parent_path,
                "pageNo": chunk.page_no,
                "content": chunk.content,
            }
            for chunk in chunk_rows
        ],
    }


async def list_documents(
    *,
    discipline: str | None = None,
    kind: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, object]:
    """Browse corpus documents with optional filters."""
    async with async_session_factory() as session:
        documents = await service.list_documents(
            session,
            discipline=discipline,
            kind=kind,
            status=status,
            limit=min(max(limit, 1), 200),
            offset=max(offset, 0),
        )
    return {
        "documents": [
            MedragDocumentOut.model_validate(doc).model_dump(
                mode="json", by_alias=True
            )
            for doc in documents
        ]
    }


async def stats() -> dict[str, object]:
    """Corpus-level counters (documents/chunks by status/kind/lang)."""
    async with async_session_factory() as session:
        return await service.corpus_stats(session)


async def read_file_excerpt(
    path: str,
    *,
    offset: int = 0,
    max_chars: int = 8000,
) -> str:
    """Read a text excerpt from the corpus tree (whitelisted, read-only)."""
    root = catalog.corpus_root().resolve()
    candidate = (root / path).resolve()
    if not candidate.is_relative_to(root):
        return "【med-rag】路径越界：仅允许读取语料库目录内文件。"
    if candidate.suffix.lower() not in _READABLE_SUFFIXES or not candidate.is_file():
        return "【med-rag】仅支持语料库内的文本文件（md/txt/html）；PDF 请用 search。"
    offset = max(0, offset)
    max_chars = max(1, min(max_chars, _MAX_EXCERPT_CHARS))
    text = await _read_text(candidate)
    excerpt = text[offset : offset + max_chars]
    header = f"【med-rag 文件】{path}（offset={offset}，共 {len(text)} 字符）"
    return f"{header}\n{excerpt}"


async def _read_text(path: Path) -> str:
    import asyncio

    def _read() -> str:
        return path.read_text(encoding="utf-8", errors="replace")

    return await asyncio.to_thread(_read)
