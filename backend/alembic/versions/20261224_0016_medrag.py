"""Add med-rag knowledge base tables.

Revision ID: 20261224_0016
Revises: 20261221_0015
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261224_0016"
down_revision: str | None = "20261221_0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "rag_documents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            primary_key=True,
        ),
        sa.Column("corpus_path", sa.String(512), nullable=False),
        sa.Column("discipline", sa.String(64), nullable=False),
        sa.Column("lang", sa.String(8), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("book_title", sa.String(255), nullable=False),
        sa.Column("edition", sa.String(64), nullable=True),
        sa.Column("semester", sa.Integer(), nullable=True),
        sa.Column("course", sa.String(255), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("license", sa.String(64), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("char_count", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.String(16),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column("content_hash", sa.String(64), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("parsed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("embedded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("corpus_path", name="uq_rag_documents_corpus_path"),
        sa.CheckConstraint(
            "lang IN ('zh', 'ja', 'en')", name="ck_rag_documents_lang_allowed"
        ),
        sa.CheckConstraint(
            "kind IN ('textbook', 'guideline', 'paper', 'drug-label', "
            "'surveillance', 'wiki', 'other')",
            name="ck_rag_documents_kind_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'parsed', 'embedded', 'failed', 'stale')",
            name="ck_rag_documents_status_allowed",
        ),
    )
    op.create_index("ix_rag_documents_status", "rag_documents", ["status"])
    op.create_index("ix_rag_documents_discipline", "rag_documents", ["discipline"])

    op.create_table(
        "rag_chunks",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            primary_key=True,
        ),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("rag_documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_no", sa.Integer(), nullable=False),
        sa.Column("book_title", sa.String(255), nullable=False),
        sa.Column("discipline", sa.String(64), nullable=False),
        sa.Column("lang", sa.String(8), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column(
            "parent_path",
            sa.String(512),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column("page_no", sa.Integer(), nullable=True),
        sa.Column(
            "chunk_kind",
            sa.String(16),
            nullable=False,
            server_default=sa.text("'paragraph'"),
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "meta",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("document_id", "chunk_no", name="uq_rag_chunks_doc_no"),
    )
    op.create_index("ix_rag_chunks_document", "rag_chunks", ["document_id"])
    op.create_index(
        "ix_rag_chunks_filters", "rag_chunks", ["discipline", "lang", "kind"]
    )


def downgrade() -> None:
    op.drop_index("ix_rag_chunks_filters", table_name="rag_chunks")
    op.drop_index("ix_rag_chunks_document", table_name="rag_chunks")
    op.drop_table("rag_chunks")
    op.drop_index("ix_rag_documents_discipline", table_name="rag_documents")
    op.drop_index("ix_rag_documents_status", table_name="rag_documents")
    op.drop_table("rag_documents")
