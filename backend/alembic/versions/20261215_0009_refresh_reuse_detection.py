"""Add prev_refresh_token_hash for refresh-token reuse detection.

Revision ID: 20261215_0009
Revises: 20261214_0008
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261215_0009"
down_revision: str | None = "20261214_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("prev_refresh_token_hash", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "prev_refresh_token_hash")
