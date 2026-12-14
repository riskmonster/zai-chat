"""Persist skill context on conversations for history-entry inheritance.

Revision ID: 20261214_0008
Revises: 20261213_0007
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261214_0008"
down_revision: str | None = "20261213_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column("skill_id", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "conversations",
        sa.Column("sub_skill_id", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("conversations", "sub_skill_id")
    op.drop_column("conversations", "skill_id")
