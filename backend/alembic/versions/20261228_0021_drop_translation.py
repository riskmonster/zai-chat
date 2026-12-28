"""drop translation pipeline tables

Revision ID: 20261228_0021
Revises: 20261227_0020
Create Date: 2026-12-28

The document-translation feature is removed end to end (upload endpoint,
worker pipeline, SSE channel). ``translation_pages``/``job_events`` rows
and the ``translation_jobs`` table are dropped; ``job_events`` only ever
carried translation job progress.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261228_0021"
down_revision: str | None = "20261227_0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JOB_STATUSES = (
    "queued",
    "scanning",
    "glossaring",
    "transcribing",
    "translating",
    "verifying",
    "rendering",
    "completed",
    "partial",
    "failed",
    "cancelled",
)

_PAGE_STATUSES = (
    "pending",
    "transcribing",
    "translating",
    "verifying",
    "succeeded",
    "failed",
    "needs_review",
    "cancelled",
)


def _in_list(statuses: tuple[str, ...]) -> str:
    return "(" + ", ".join(f"'{status}'" for status in statuses) + ")"


def upgrade() -> None:
    op.drop_index("ix_job_events_job_sequence", table_name="job_events")
    op.drop_table("job_events")
    op.drop_index("ix_translation_pages_job_status", table_name="translation_pages")
    op.drop_table("translation_pages")
    op.drop_index("ix_translation_jobs_owner_created", table_name="translation_jobs")
    op.drop_table("translation_jobs")


def downgrade() -> None:
    op.create_table(
        "translation_jobs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("source_path", sa.String(512), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("source_lang", sa.String(8), server_default=sa.text("'zh'"), nullable=False),
        sa.Column("target_lang", sa.String(8), server_default=sa.text("'ja'"), nullable=False),
        sa.Column("doc_type", sa.String(32), server_default=sa.text("'other'"), nullable=False),
        sa.Column("glossary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("has_text_layer", sa.Boolean(), nullable=True),
        sa.Column("status", sa.String(16), server_default=sa.text("'queued'"), nullable=False),
        sa.Column("counters", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("artifact_path", sa.String(512), nullable=True),
        sa.Column("error_code", sa.String(128), nullable=True),
        sa.Column("error_message", sa.String(512), nullable=True),
        sa.Column(
            "cancel_requested",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("request_id", sa.String(128), nullable=False),
        sa.Column(
            "last_event_sequence",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"status IN {_in_list(_JOB_STATUSES)}", name="ck_translation_jobs_status_allowed"
        ),
    )
    op.create_index(
        "ix_translation_jobs_owner_created",
        "translation_jobs",
        ["user_id", sa.text("created_at DESC")],
    )

    op.create_table(
        "translation_pages",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            primary_key=True,
        ),
        sa.Column(
            "job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("translation_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("source_blocks", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("translated_blocks", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("verify_report", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(16), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error_code", sa.String(128), nullable=True),
        sa.Column("error_message", sa.String(512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("job_id", "page_no", name="uq_translation_pages_job_page"),
        sa.CheckConstraint(
            f"status IN {_in_list(_PAGE_STATUSES)}", name="ck_translation_pages_status_allowed"
        ),
    )
    op.create_index(
        "ix_translation_pages_job_status", "translation_pages", ["job_id", "status"]
    )

    op.create_table(
        "job_events",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["translation_jobs.id"],
            name=op.f("fk_job_events_job_id_translation_jobs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_events")),
        sa.UniqueConstraint("job_id", "sequence", name="uq_job_events_job_sequence"),
    )
    op.create_index("ix_job_events_job_sequence", "job_events", ["job_id", "sequence"])
