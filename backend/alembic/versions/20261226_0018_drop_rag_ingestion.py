"""Drop rag_documents/rag_chunks ingestion tables.

The corpus metadata registry (``medrag_*`` tables fed by
``app/domains/rag_document``) is now the only persisted knowledge-base
state; file content is converted on demand from ``corpus_path`` instead of
being stored as chunks.

Revision ID: 20261226_0018
Revises: 20261226_0017
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261226_0018"
down_revision: str | None = "20261226_0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_table("rag_chunks")
    op.drop_table("rag_documents")


def downgrade() -> None:
    raise NotImplementedError("rag ingestion tables were retired; restore from backup")
