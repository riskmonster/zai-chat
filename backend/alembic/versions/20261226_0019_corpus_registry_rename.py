"""Rename medrag_* registry tables to corpus_*.

The medrag retrieval/ingestion subdomain was removed; the metadata registry
survives as ``corpus_*`` tables fed by ``app/domains/rag_document``. Table,
constraint and index names are renamed so no ``medrag`` identifiers remain.

Revision ID: 20261226_0019
Revises: 20261226_0018
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261226_0019"
down_revision: str | None = "20261226_0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE_RENAMES = [
    ("medrag_disciplines", "corpus_disciplines"),
    ("medrag_collections", "corpus_collections"),
    ("medrag_corpus_items", "corpus_items"),
    ("medrag_item_guideline", "corpus_item_guideline"),
    ("medrag_item_paper", "corpus_item_paper"),
    ("medrag_item_drug_label", "corpus_item_drug_label"),
    ("medrag_item_surveillance", "corpus_item_surveillance"),
]

# Token replacements applied to constraint/index names, longest first.
_UP_REPLACEMENTS = (
    ("medrag_corpus_items", "corpus_items"),
    ("medrag_item_guideline", "corpus_item_guideline"),
    ("medrag_item_paper", "corpus_item_paper"),
    ("medrag_item_drug_label", "corpus_item_drug_label"),
    ("medrag_item_surveillance", "corpus_item_surveillance"),
    ("medrag_disciplines", "corpus_disciplines"),
    ("medrag_collections", "corpus_collections"),
)

_DOWN_REPLACEMENTS = tuple((new, old) for old, new in _UP_REPLACEMENTS)


def _rename_constraints(up: bool) -> None:
    """Rename every constraint/index containing 'medrag' or 'corpus' tokens."""
    if up:
        needle, replacements, cleanup = "medrag", _UP_REPLACEMENTS, (
            ("ck_corpus_items_ck_corpus_items_", "ck_corpus_items_"),
        )
    else:
        needle, replacements = "corpus", _DOWN_REPLACEMENTS
        cleanup = (
            (
                "ck_medrag_corpus_items_kind_allowed",
                "ck_medrag_corpus_items_ck_medrag_corpus_items_kind_allowed",
            ),
            (
                "ck_medrag_corpus_items_lang_allowed",
                "ck_medrag_corpus_items_ck_medrag_corpus_items_lang_allowed",
            ),
        )
    pairs = ", ".join(f"('{old}', '{new}')" for old, new in replacements)
    cleanups = ", ".join(f"('{old}', '{new}')" for old, new in cleanup)
    ddl_template = """
        DO $$
        DECLARE
            r record;
            pair record;
            v_new text;
        BEGIN
            FOR r IN
                SELECT conrelid::regclass::text AS tbl, conname
                FROM pg_constraint
                WHERE connamespace = 'public'::regnamespace
                  AND conname LIKE '%@NEEDLE@%'
            LOOP
                v_new := r.conname;
                FOR pair IN SELECT * FROM (VALUES @PAIRS@) AS t(old, new) LOOP
                    v_new := replace(v_new, pair.old, pair.new);
                END LOOP;
                FOR pair IN SELECT * FROM (VALUES @CLEANUPS@) AS t(old, new) LOOP
                    v_new := replace(v_new, pair.old, pair.new);
                END LOOP;
                IF v_new <> r.conname THEN
                    EXECUTE format(
                        'ALTER TABLE %s RENAME CONSTRAINT %I TO %I',
                        r.tbl, r.conname, v_new
                    );
                END IF;
            END LOOP;
            FOR r IN
                SELECT tablename, indexname
                FROM pg_indexes
                WHERE schemaname = 'public' AND indexname LIKE '%@NEEDLE@%'
            LOOP
                v_new := r.indexname;
                FOR pair IN SELECT * FROM (VALUES @PAIRS@) AS t(old, new) LOOP
                    v_new := replace(v_new, pair.old, pair.new);
                END LOOP;
                FOR pair IN SELECT * FROM (VALUES @CLEANUPS@) AS t(old, new) LOOP
                    v_new := replace(v_new, pair.old, pair.new);
                END LOOP;
                IF v_new <> r.indexname THEN
                    EXECUTE format('ALTER INDEX %I RENAME TO %I', r.indexname, v_new);
                END IF;
            END LOOP;
        END $$;
        """
    ddl_block = (
        ddl_template.replace("@NEEDLE@", needle)
        .replace("@PAIRS@", pairs)
        .replace("@CLEANUPS@", cleanups)
    )
    op.execute(ddl_block)


def upgrade() -> None:
    for old, new in _TABLE_RENAMES:
        op.rename_table(old, new)
    _rename_constraints(up=True)


def downgrade() -> None:
    _rename_constraints(up=False)
    for old, new in reversed(_TABLE_RENAMES):
        op.rename_table(new, old)
