"""Add rag_document metadata registry tables.

Revision ID: 20261226_0017
Revises: 20261224_0016
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261226_0017"
down_revision: str | None = "20261224_0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "medrag_disciplines",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            primary_key=True,
        ),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("name", name="uq_medrag_disciplines_name"),
    )

    op.create_table(
        "medrag_collections",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            primary_key=True,
        ),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("root_path", sa.String(512), nullable=False),
        sa.Column("lang", sa.String(8), nullable=False),
        sa.Column("kind", sa.String(32), nullable=True),
        sa.Column("license_default", sa.String(64), nullable=True),
        sa.Column("attrs_kind", sa.String(32), nullable=True),
        sa.Column("parser", sa.String(64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("key", name="uq_medrag_collections_key"),
    )

    op.create_table(
        "medrag_corpus_items",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            primary_key=True,
        ),
        sa.Column("corpus_path", sa.String(512), nullable=False),
        sa.Column(
            "collection_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("medrag_collections.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "discipline_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("medrag_disciplines.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("lang", sa.String(8), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("book_title", sa.String(512), nullable=True),
        sa.Column("title_key", sa.String(512), nullable=False),
        sa.Column("suffix", sa.String(8), nullable=True),
        sa.Column("byte_size", sa.BigInteger(), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("license", sa.String(64), nullable=True),
        sa.Column("fetched_at", sa.Date(), nullable=True),
        sa.Column("textbook_ref", sa.String(255), nullable=True),
        sa.Column("curriculum_ref", sa.String(255), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "flags",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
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
        sa.UniqueConstraint("corpus_path", name="uq_medrag_corpus_items_path"),
        sa.CheckConstraint(
            "lang IN ('zh', 'ja', 'en')", name="ck_medrag_corpus_items_lang_allowed"
        ),
        sa.CheckConstraint(
            "kind IN ('textbook', 'guideline', 'paper', 'drug-label', "
            "'surveillance', 'wiki', 'other')",
            name="ck_medrag_corpus_items_kind_allowed",
        ),
    )
    op.create_index("ix_medrag_corpus_items_discipline", "medrag_corpus_items", ["discipline_id"])
    op.create_index("ix_medrag_corpus_items_title_key", "medrag_corpus_items", ["title_key"])
    op.create_index("ix_medrag_corpus_items_kind_lang", "medrag_corpus_items", ["kind", "lang"])

    for table in (
        "medrag_item_guideline",
        "medrag_item_paper",
        "medrag_item_drug_label",
        "medrag_item_surveillance",
    ):
        op.create_table(
            table,
            sa.Column(
                "item_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("medrag_corpus_items.id", ondelete="CASCADE"),
                primary_key=True,
            ),
        )

    op.add_column(
        "medrag_item_guideline",
        sa.Column("society", sa.String(255), nullable=True),
    )
    op.add_column(
        "medrag_item_guideline",
        sa.Column("year", sa.Integer(), nullable=True),
    )
    op.add_column(
        "medrag_item_guideline",
        sa.Column("journal", sa.String(255), nullable=True),
    )
    op.add_column(
        "medrag_item_guideline",
        sa.Column("summary_html_path", sa.String(512), nullable=True),
    )

    op.add_column("medrag_item_paper", sa.Column("author", sa.String(255), nullable=True))
    op.add_column("medrag_item_paper", sa.Column("journal", sa.String(255), nullable=True))
    op.add_column("medrag_item_paper", sa.Column("year", sa.Integer(), nullable=True))

    op.add_column("medrag_item_drug_label", sa.Column("doc_kind", sa.String(64), nullable=True))
    op.add_column("medrag_item_drug_label", sa.Column("item_name", sa.String(255), nullable=True))
    op.add_column("medrag_item_drug_label", sa.Column("brand", sa.String(255), nullable=True))
    op.add_column("medrag_item_drug_label", sa.Column("version", sa.String(64), nullable=True))

    op.add_column("medrag_item_surveillance", sa.Column("series", sa.String(64), nullable=True))
    op.add_column(
        "medrag_item_surveillance",
        sa.Column("issue_label", sa.String(255), nullable=True),
    )
    op.add_column("medrag_item_surveillance", sa.Column("pub_date", sa.Date(), nullable=True))

    op.add_column(
        "rag_documents",
        sa.Column("corpus_item_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_rag_documents_corpus_item",
        "rag_documents",
        "medrag_corpus_items",
        ["corpus_item_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_rag_documents_corpus_item", "rag_documents", ["corpus_item_id"])


def downgrade() -> None:
    op.drop_index("ix_rag_documents_corpus_item", table_name="rag_documents")
    op.drop_constraint("fk_rag_documents_corpus_item", "rag_documents", type_="foreignkey")
    op.drop_column("rag_documents", "corpus_item_id")
    for table in (
        "medrag_item_surveillance",
        "medrag_item_drug_label",
        "medrag_item_paper",
        "medrag_item_guideline",
    ):
        op.drop_table(table)
    op.drop_index("ix_medrag_corpus_items_kind_lang", table_name="medrag_corpus_items")
    op.drop_index("ix_medrag_corpus_items_title_key", table_name="medrag_corpus_items")
    op.drop_index("ix_medrag_corpus_items_discipline", table_name="medrag_corpus_items")
    op.drop_table("medrag_corpus_items")
    op.drop_table("medrag_collections")
    op.drop_table("medrag_disciplines")
