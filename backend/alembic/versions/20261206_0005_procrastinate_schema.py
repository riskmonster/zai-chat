"""Apply the Procrastinate job-queue schema.

Revision ID: 20261206_0005
Revises: 20261206_0004
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from procrastinate.contrib.alembic.migrations_utils import execute_script
from sqlalchemy.engine import Connection

from alembic import op

revision: str = "20261206_0005"
down_revision: str | None = "20261206_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _schema_sql() -> str:
    from importlib import resources

    return (
        resources.files("procrastinate.sql")
        .joinpath("schema.sql")
        .read_text(encoding="utf-8")
    )


def upgrade() -> None:
    bind = op.get_bind()
    assert isinstance(bind, Connection)
    execute_script(_schema_sql())


def downgrade() -> None:
    raise NotImplementedError("Procrastinate schema downgrade is not supported")
