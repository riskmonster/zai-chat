"""Add messages.error_code column and backfill from content payload.

Revision ID: 20261212_0006
Revises: 20261206_0005
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261212_0006"
down_revision: str | None = "20261206_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "messages",
        sa.Column("error_code", sa.String(length=64), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE messages SET error_code = content->>'errorCode' "
            "WHERE content ? 'errorCode'"
        )
    )
    op.execute(sa.text("UPDATE messages SET content = content - 'errorCode'"))


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE messages SET content = content || "
            "jsonb_build_object('errorCode', error_code) "
            "WHERE error_code IS NOT NULL"
        )
    )
    op.drop_column("messages", "error_code")
