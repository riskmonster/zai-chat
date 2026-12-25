"""Med-rag API schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from app.schemas.common import CamelModel


class MedragDocumentOut(CamelModel):
    id: UUID
    corpus_path: str
    discipline: str
    lang: str
    kind: str
    book_title: str
    edition: str | None = None
    semester: int | None = None
    course: str | None = None
    source_url: str | None = None
    license: str | None = None
    page_count: int | None = None
    char_count: int | None = None
    status: str
    error: str | None = None
    parsed_at: datetime | None = None
    embedded_at: datetime | None = None


class MedragSearchHitOut(CamelModel):
    chunk_id: str
    document_id: str
    book_title: str
    discipline: str
    lang: str
    kind: str
    parent_path: str
    page_no: int | None = None
    citation: str
    score: float
    content: str


class MedragStatsOut(CamelModel):
    documents: int
    chunks: int
    documents_by_status: dict[str, int]
    chunks_by_kind: dict[str, int]
    chunks_by_lang: dict[str, int]
    chunks_by_discipline: dict[str, int]
