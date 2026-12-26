"""Corpus metadata registry tables (corpus_*).

File-system source of truth lives in ``app/domains/rag_document/``;
``refresh_metadata`` upserts these tables. Rows store metadata and corpus
paths only — file contents are resolved on demand from the corpus root.
"""

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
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


class CorpusDiscipline(Base):
    """Controlled vocabulary of corpus disciplines."""

    __tablename__ = "corpus_disciplines"

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class CorpusCollection(Base):
    """A named corpus set (guidelines, pmda, niid, wiki, zh-open, ...)."""

    __tablename__ = "corpus_collections"

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    root_path: Mapped[str] = mapped_column(String(512), nullable=False)
    lang: Mapped[str] = mapped_column(String(8), nullable=False)
    kind: Mapped[str | None] = mapped_column(String(32), nullable=True)
    license_default: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attrs_kind: Mapped[str | None] = mapped_column(String(32), nullable=True)
    parser: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class CorpusItem(Base):
    """One corpus file's authoritative metadata (one row per file)."""

    __tablename__ = "corpus_items"
    __table_args__ = (
        CheckConstraint(
            "lang IN (" + ", ".join(f"'{lang}'" for lang in RAG_LANGS) + ")",
            name="lang_allowed",
        ),
        CheckConstraint(
            "kind IN (" + ", ".join(f"'{kind}'" for kind in RAG_KINDS) + ")",
            name="kind_allowed",
        ),
        Index("ix_corpus_items_discipline", "discipline_id"),
        Index("ix_corpus_items_title_key", "title_key"),
        Index("ix_corpus_items_kind_lang", "kind", "lang"),
    )

    id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    corpus_path: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    collection_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        ForeignKey("corpus_collections.id", ondelete="CASCADE"),
        nullable=False,
    )
    discipline_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        ForeignKey("corpus_disciplines.id", ondelete="CASCADE"),
        nullable=False,
    )
    lang: Mapped[str] = mapped_column(String(8), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(Text(), nullable=False)
    book_title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    title_key: Mapped[str] = mapped_column(String(512), nullable=False)
    suffix: Mapped[str | None] = mapped_column(String(8), nullable=True)
    byte_size: Mapped[int | None] = mapped_column(BigInteger(), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text(), nullable=True)
    license: Mapped[str | None] = mapped_column(String(64), nullable=True)
    fetched_at: Mapped[date | None] = mapped_column(Date(), nullable=True)
    textbook_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    curriculum_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    note: Mapped[str | None] = mapped_column(Text(), nullable=True)
    flags: Mapped[list[str]] = mapped_column(
        JSONB(), nullable=False, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    collection: Mapped["CorpusCollection"] = relationship()
    discipline: Mapped["CorpusDiscipline"] = relationship()


class _ItemAttrsBase:
    """Shared columns for the 1:1 kind attribute side tables."""

    item_id: Mapped[UUID] = mapped_column(
        PostgresUUID(as_uuid=True),
        ForeignKey("corpus_items.id", ondelete="CASCADE"),
        primary_key=True,
    )


class CorpusItemGuideline(_ItemAttrsBase, Base):
    __tablename__ = "corpus_item_guideline"

    society: Mapped[str | None] = mapped_column(String(255), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    journal: Mapped[str | None] = mapped_column(String(255), nullable=True)
    summary_html_path: Mapped[str | None] = mapped_column(String(512), nullable=True)


class CorpusItemPaper(_ItemAttrsBase, Base):
    __tablename__ = "corpus_item_paper"

    author: Mapped[str | None] = mapped_column(String(255), nullable=True)
    journal: Mapped[str | None] = mapped_column(String(255), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer(), nullable=True)


class CorpusItemDrugLabel(_ItemAttrsBase, Base):
    __tablename__ = "corpus_item_drug_label"

    doc_kind: Mapped[str | None] = mapped_column(String(64), nullable=True)
    item_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    brand: Mapped[str | None] = mapped_column(String(255), nullable=True)
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)


class CorpusItemSurveillance(_ItemAttrsBase, Base):
    __tablename__ = "corpus_item_surveillance"

    series: Mapped[str | None] = mapped_column(String(64), nullable=True)
    issue_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pub_date: Mapped[date | None] = mapped_column(Date(), nullable=True)


__all__ = [
    "CorpusCollection",
    "CorpusDiscipline",
    "CorpusItem",
    "CorpusItemDrugLabel",
    "CorpusItemGuideline",
    "CorpusItemPaper",
    "CorpusItemSurveillance",
]
