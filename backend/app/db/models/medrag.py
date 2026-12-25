from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PostgresUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

RAG_LANGS = ("zh", "ja", "en")
RAG_KINDS = (
    "textbook",
    "guideline",
    "paper",
    "drug-label",
    "surveillance",
    "wiki",
    "other",
)
RAG_DOC_STATUSES = ("pending", "parsed", "embedded", "failed", "stale")


class RagDocument(Base):
    """One corpus source file (PDF/HTML/MD) tracked for ingestion."""

    __tablename__ = "rag_documents"
    __table_args__ = (
        CheckConstraint(
            "lang IN (" + ", ".join(f"'{lang}'" for lang in RAG_LANGS) + ")",
            name="lang_allowed",
        ),
        CheckConstraint(
            "kind IN (" + ", ".join(f"'{kind}'" for kind in RAG_KINDS) + ")",
            name="kind_allowed",
        ),
        CheckConstraint(
            "status IN (" + ", ".join(f"'{s}'" for s in RAG_DOC_STATUSES) + ")",
            name="status_allowed",
        ),
        Index("ix_rag_documents_status", "status"),
        Index("ix_rag_documents_discipline", "discipline"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    corpus_path: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    discipline: Mapped[str] = mapped_column(String(64), nullable=False)
    lang: Mapped[str] = mapped_column(String(8), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    book_title: Mapped[str] = mapped_column(String(255), nullable=False)
    edition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    semester: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    course: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text(), nullable=True)
    license: Mapped[str | None] = mapped_column(String(64), nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    char_count: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'pending'")
    )
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error: Mapped[str | None] = mapped_column(Text(), nullable=True)
    parsed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    embedded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    chunks: Mapped[list["RagChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class RagChunk(Base):
    """Retrieval unit: parent-path aware passage with denormalized filters."""

    __tablename__ = "rag_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_no", name="uq_rag_chunks_doc_no"),
        Index("ix_rag_chunks_document", "document_id"),
        Index("ix_rag_chunks_filters", "discipline", "lang", "kind"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    document_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        ForeignKey("rag_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_no: Mapped[int] = mapped_column(Integer(), nullable=False)
    book_title: Mapped[str] = mapped_column(String(255), nullable=False)
    discipline: Mapped[str] = mapped_column(String(64), nullable=False)
    lang: Mapped[str] = mapped_column(String(8), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    parent_path: Mapped[str] = mapped_column(String(512), nullable=False, server_default="")
    page_no: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    chunk_kind: Mapped[str] = mapped_column(String(16), nullable=False, server_default="paragraph")
    content: Mapped[str] = mapped_column(Text(), nullable=False)
    meta: Mapped[dict[str, object]] = mapped_column(
        JSONB(), nullable=False, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    document: Mapped[RagDocument] = relationship(back_populates="chunks")
