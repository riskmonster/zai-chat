"""drop files table and translation_jobs file/message bindings

Revision ID: 20261227_0020
Revises: 20261226_0019
Create Date: 2026-12-27

The chat attachment chain and ``/files/*`` endpoints are removed; document
translation now ingests via ``POST /translations/upload`` and stores
artifacts under ``translation_storage_dir``. ``files`` rows and the
``translation_jobs`` bindings that referenced them are dropped.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261227_0020"
down_revision: str | None = "20261226_0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("translation_jobs", "artifact_file_id")
    op.drop_column("translation_jobs", "conversation_id")
    op.drop_column("translation_jobs", "message_id")
    op.drop_column("translation_jobs", "file_id")
    op.drop_table("files")


def downgrade() -> None:
    op.create_table(
        "files",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_path", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default=sa.text("'active'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "kind IN ('pdf', 'image', 'document', 'artifact')",
            name="kind_allowed",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_files_owner_created",
        "files",
        ["user_id", sa.text("created_at DESC")],
    )
    uuid = postgresql.UUID(as_uuid=True)
    op.add_column("translation_jobs", sa.Column("file_id", uuid, nullable=True))
    op.add_column("translation_jobs", sa.Column("message_id", uuid, nullable=True))
    op.add_column(
        "translation_jobs", sa.Column("conversation_id", uuid, nullable=True)
    )
    op.add_column(
        "translation_jobs", sa.Column("artifact_file_id", uuid, nullable=True)
    )
    op.create_foreign_key(
        "translation_jobs_file_id_fkey", "translation_jobs", "files",
        ["file_id"], ["id"], ondelete="SET NULL",
    )
    op.create_foreign_key(
        "translation_jobs_message_id_fkey", "translation_jobs", "messages",
        ["message_id"], ["id"], ondelete="SET NULL",
    )
    op.create_foreign_key(
        "translation_jobs_conversation_id_fkey", "translation_jobs", "conversations",
        ["conversation_id"], ["id"], ondelete="SET NULL",
    )
    op.create_foreign_key(
        "translation_jobs_artifact_file_id_fkey", "translation_jobs", "files",
        ["artifact_file_id"], ["id"], ondelete="SET NULL",
    )
