"""files.extracted_text: cache of parsed attachment text for run context.

Revision ID: 20261221_0015
Revises: 20261221_0014
"""

import sqlalchemy as sa

from alembic import op

revision: str = "20261221_0015"
down_revision: str | None = "20261221_0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "files",
        sa.Column("extracted_text", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("files", "extracted_text")
