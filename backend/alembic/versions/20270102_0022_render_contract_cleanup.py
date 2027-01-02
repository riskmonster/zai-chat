"""rewrite legacy message content into the canonical render envelope

Revision ID: 20270102_0022
Revises: 20261228_0021
Create Date: 2027-01-02

Historical ``doc`` rows become ``blocks`` envelopes and historical
``translation_jobs`` rows are projected into a readable ``markdown``
placeholder. This is a forward-only data migration: the source shapes can
no longer be reconstructed after the legacy models are removed.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20270102_0022"
down_revision: str | None = "20261228_0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FALLBACK_TEXT = "消息内容无法解析，已跳过该条回复。"


def upgrade() -> None:
    # doc -> blocks (preserve the original block sequence)
    op.execute(
        sa.text(
            """
            UPDATE messages
            SET content = jsonb_build_object(
                'type', 'blocks',
                'result', jsonb_build_object('blocks', content -> 'blocks')
            )
            WHERE content ->> 'type' = 'doc'
              AND jsonb_typeof(content -> 'blocks') = 'array'
            """
        )
    )
    # malformed doc rows fall back to a markdown placeholder
    op.execute(
        sa.text(
            """
            UPDATE messages
            SET content = jsonb_build_object(
                'type', 'markdown',
                'result', jsonb_build_object('text', :fallback)
            )
            WHERE content ->> 'type' = 'doc'
              AND jsonb_typeof(content -> 'blocks') <> 'array'
            """
        ).bindparams(fallback=_FALLBACK_TEXT)
    )
    # translation_jobs -> readable markdown placeholder (keep file names)
    op.execute(
        sa.text(
            """
            UPDATE messages
            SET content = jsonb_build_object(
                'type', 'markdown',
                'result', jsonb_build_object(
                    'text',
                    '[文档翻译任务] ' || COALESCE((
                        SELECT string_agg(job ->> 'fileName', '、')
                        FROM jsonb_array_elements(content -> 'result' -> 'jobs') AS job
                    ), '')
                )
            )
            WHERE content ->> 'type' = 'translation_jobs'
              AND jsonb_typeof(content -> 'result' -> 'jobs') = 'array'
            """
        )
    )
    # malformed translation_jobs rows fall back to a markdown placeholder
    op.execute(
        sa.text(
            """
            UPDATE messages
            SET content = jsonb_build_object(
                'type', 'markdown',
                'result', jsonb_build_object('text', :fallback)
            )
            WHERE content ->> 'type' = 'translation_jobs'
              AND jsonb_typeof(content -> 'result' -> 'jobs') <> 'array'
            """
        ).bindparams(fallback=_FALLBACK_TEXT)
    )


def downgrade() -> None:
    # Forward-only data migration: legacy shapes cannot be reconstructed.
    pass
