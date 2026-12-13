"""Add skill params/sub-skill/credential source to runs and key_source to model configs.

Revision ID: 20261213_0007
Revises: 20261212_0006
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261213_0007"
down_revision: str | None = "20261212_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "generation_runs",
        sa.Column("sub_skill_id", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "generation_runs",
        sa.Column("skill_params", postgresql.JSONB(), nullable=True),
    )
    op.add_column(
        "generation_runs",
        sa.Column("credential_source", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "user_model_configs",
        sa.Column(
            "key_source",
            sa.String(length=16),
            server_default=sa.text("'user'"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "key_source_allowed",
        "user_model_configs",
        "key_source IN ('user', 'platform')",
    )


def downgrade() -> None:
    op.drop_constraint("key_source_allowed", "user_model_configs", type_="check")
    op.drop_column("user_model_configs", "key_source")
    op.drop_column("generation_runs", "credential_source")
    op.drop_column("generation_runs", "skill_params")
    op.drop_column("generation_runs", "sub_skill_id")
