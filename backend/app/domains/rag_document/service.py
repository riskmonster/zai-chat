"""Refresh the corpus_* metadata tables from the file registry.

Single direction: ``*.meta.yaml`` files -> ``corpus_*`` tables. The DB
stores metadata and corpus paths only — never file contents — and never
writes back to the files.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.rag_document import (
    CorpusCollection,
    CorpusDiscipline,
    CorpusItem,
    CorpusItemDrugLabel,
    CorpusItemGuideline,
    CorpusItemPaper,
    CorpusItemSurveillance,
)
from app.domains.rag_document import loader
from app.domains.rag_document.loader import LoadedEntry, ScanResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class CollectionSpec:
    """How a corpus path prefix maps to a ``corpus_collections`` row."""

    key: str
    root_path: str
    lang: str
    parser: str = "meta-yaml"


# Corpus paths follow ``<layer>/<discipline>/<kind>/<rest>`` where layer is
# ``zh`` or ``jp`` (jp layer carries ja content). Collections are derived
# from the kind segment so the mapping survives discipline additions.
_LAYER_LANGS = {"zh": "zh", "jp": "ja"}
OTHER_COLLECTION = CollectionSpec("other", "", "")


def collection_for(corpus_path: str) -> CollectionSpec:
    """Resolve the collection spec for a corpus path (posix separators)."""
    parts = corpus_path.split("/")
    if len(parts) >= 3 and parts[0] in _LAYER_LANGS:
        layer = parts[0]
        lang = _LAYER_LANGS[layer]
        kinddir = parts[2]
        return CollectionSpec(
            key=f"{kinddir}-{lang}",
            root_path=f"{layer}/*/{kinddir}",
            lang=lang,
        )
    return OTHER_COLLECTION

_ATTRS_MODELS = {
    "guideline": CorpusItemGuideline,
    "paper": CorpusItemPaper,
    "drug-label": CorpusItemDrugLabel,
    "surveillance": CorpusItemSurveillance,
}

_DATE_ATTR_FIELDS = {"pub_date"}


def _empty_str_list() -> list[str]:
    return []


@dataclass(slots=True)
class RefreshReport:
    """Outcome of one ``refresh_metadata`` run."""

    scanned_entries: int = 0
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    missing_files: list[str] = field(default_factory=_empty_str_list)
    unclassified: list[str] = field(default_factory=_empty_str_list)
    collections: int = 0
    disciplines: int = 0


def _parse_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _attrs_kwargs(kind: str, attrs: dict[str, Any] | None) -> dict[str, Any]:
    if not attrs:
        return {}
    kwargs: dict[str, Any] = {}
    for key, value in attrs.items():
        if key in _DATE_ATTR_FIELDS and isinstance(value, str):
            kwargs[key] = _parse_date(value)
        else:
            kwargs[key] = value
    return kwargs


async def _get_or_create_discipline(
    session: AsyncSession, cache: dict[str, UUID], name: str
) -> UUID:
    if name in cache:
        return cache[name]
    row = await session.scalar(select(CorpusDiscipline).where(CorpusDiscipline.name == name))
    if row is None:
        row = CorpusDiscipline(name=name)
        session.add(row)
        await session.flush()
    cache[name] = row.id
    return row.id


async def _get_or_create_collection(
    session: AsyncSession, cache: dict[str, UUID], spec: CollectionSpec
) -> UUID:
    if spec.key in cache:
        return cache[spec.key]
    row = await session.scalar(select(CorpusCollection).where(CorpusCollection.key == spec.key))
    if row is None:
        row = CorpusCollection(
            key=spec.key,
            root_path=spec.root_path,
            lang=spec.lang or "ja",
            parser=spec.parser,
        )
        session.add(row)
        await session.flush()
    cache[spec.key] = row.id
    return row.id


async def _replace_attrs(
    session: AsyncSession, item_id: UUID, kind: str, attrs: dict[str, Any] | None
) -> None:
    model = _ATTRS_MODELS.get(kind)
    if model is not None:
        # ORM-enabled delete keeps the session identity map in sync.
        await session.execute(delete(model).where(model.item_id == item_id))
    if model is None or not attrs:
        return
    session.add(model(item_id=item_id, **_attrs_kwargs(kind, attrs)))


async def refresh_metadata(
    session: AsyncSession,
    *,
    corpus_paths: Iterable[str] | None = None,
    corpus_root: Path | None = None,
    domain_dir: Path | None = None,
) -> RefreshReport:
    """Load the file registry and upsert ``corpus_*`` tables.

    Raises ``ValueError`` when the registry itself is invalid (parse errors
    or ``index.json`` integrity mismatches); nothing is written in that case.
    """
    scan_kwargs = {"domain_dir": domain_dir} if domain_dir else {}
    result: ScanResult = loader.scan(**scan_kwargs)
    issues = loader.verify_index(loader.load_index(**scan_kwargs), result)
    errors = [issue for issue in issues if issue.severity == "error"]
    if result.has_errors or errors:
        detail = "; ".join(f"{i.path}: {i.message}" for i in [*result.issues, *errors])
        raise ValueError(f"rag_document registry invalid: {detail[:2000]}")

    root = corpus_root or loader.default_corpus_root()
    missing, _present = loader.check_corpus_paths(result.entries, root)
    missing_set = set(missing)

    report = RefreshReport(scanned_entries=len(result.entries))
    report.missing_files = sorted(missing_set)
    covered = {entry.corpus_path for entry in result.entries}
    if corpus_paths is not None:
        report.unclassified = sorted(set(corpus_paths) - covered)

    discipline_cache: dict[str, UUID] = {}
    collection_cache: dict[str, UUID] = {}
    now = datetime.now(UTC)

    for entry in result.entries:
        if entry.corpus_path in missing_set:
            continue
        spec = collection_for(entry.corpus_path)
        discipline_id = await _get_or_create_discipline(session, discipline_cache, entry.discipline)
        collection_id = await _get_or_create_collection(session, collection_cache, spec)

        existing = await session.scalar(
            select(CorpusItem).where(CorpusItem.corpus_path == entry.corpus_path)
        )
        fields = _item_fields(entry, root)
        if existing is None:
            item = CorpusItem(
                corpus_path=entry.corpus_path,
                collection_id=collection_id,
                discipline_id=discipline_id,
                **fields,
            )
            session.add(item)
            await session.flush()
            report.created += 1
        else:
            changed = False
            for key, value in fields.items():
                if getattr(existing, key) != value:
                    setattr(existing, key, value)
                    changed = True
            if existing.collection_id != collection_id:
                existing.collection_id = collection_id
                changed = True
            if existing.discipline_id != discipline_id:
                existing.discipline_id = discipline_id
                changed = True
            if changed:
                existing.updated_at = now
                report.updated += 1
            else:
                report.unchanged += 1
            item = existing
        await _replace_attrs(session, item.id, entry.kind, entry.attrs)

    await session.commit()

    report.collections = len(collection_cache)
    report.disciplines = len(discipline_cache)
    return report


def _item_fields(entry: LoadedEntry, corpus_root: Path) -> dict[str, Any]:
    target = corpus_root / entry.corpus_path
    try:
        byte_size = target.stat().st_size
    except OSError:
        byte_size = None
    return {
        "lang": entry.lang,
        "kind": entry.kind,
        "title": entry.title,
        "book_title": entry.book_title or entry.title,
        "title_key": entry.title_key,
        "suffix": Path(entry.corpus_path).suffix.lstrip(".").lower() or None,
        "byte_size": byte_size,
        "source_url": entry.source_url,
        "license": entry.license,
        "fetched_at": _parse_date(entry.fetched_at),
        "textbook_ref": entry.textbook_ref,
        "curriculum_ref": entry.curriculum_ref,
        "note": entry.note,
        "flags": list(entry.flags),
    }


__all__ = [
    "OTHER_COLLECTION",
    "CollectionSpec",
    "RefreshReport",
    "collection_for",
    "refresh_metadata",
]
