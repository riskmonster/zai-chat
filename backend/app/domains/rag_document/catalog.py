"""Corpus catalog: resolve registry entries to files on disk.

The file-system registry under ``app/domains/rag_document/`` is the single
source of truth for corpus metadata (discipline/lang/kind/title/provenance).
This module is a thin adapter: it loads the registry and yields
``DocumentSpec`` records (corpus_path -> absolute file path) for callers
that need on-disk file resolution (e.g. file-to-markdown pipelines).
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings
from app.domains.rag_document import loader as rag_loader

logger = logging.getLogger(__name__)

DEFAULT_CORPUS_ROOT = BACKEND_DIR / "shared_documents"


@dataclass(frozen=True, slots=True)
class DocumentSpec:
    """A corpus file discovered by scanning, before DB persistence."""

    corpus_path: str  # posix-style path relative to corpus root
    abs_path: Path
    discipline: str
    lang: str  # zh | ja | en
    kind: str  # textbook | guideline | paper | drug-label | surveillance | wiki | other
    book_title: str
    edition: str | None = None
    semester: int | None = None
    course: str | None = None
    source_url: str | None = None
    license: str | None = None
    year: int | None = None
    society: str | None = None
    journal: str | None = None

    @property
    def suffix(self) -> str:
        return self.abs_path.suffix.lower()


def corpus_root() -> Path:
    configured = get_settings().corpus_root.strip()
    root = Path(configured) if configured else DEFAULT_CORPUS_ROOT
    return root.resolve()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def content_hash(path: Path) -> str:
    return _sha256_file(path)


def scan_corpus(
    root: Path | None = None, *, domain_dir: Path | None = None
) -> list[DocumentSpec]:
    """Return every registered corpus file under the corpus root.

    Entries whose file is missing on disk are skipped (``refresh_metadata``
    reports them separately); registry parse errors propagate as ``ValueError``.
    """
    base = (root or corpus_root()).resolve()
    result = rag_loader.scan(domain_dir or rag_loader.DOMAIN_DIR)
    if result.has_errors:
        detail = "; ".join(f"{i.path}: {i.message}" for i in result.issues[:5])
        raise ValueError(f"rag_document registry invalid: {detail}")

    specs: list[DocumentSpec] = []
    seen: set[str] = set()
    for entry in result.entries:
        if entry.corpus_path in seen:
            continue
        abs_path = base / entry.corpus_path
        if not abs_path.is_file():
            continue
        seen.add(entry.corpus_path)
        attrs = entry.attrs or {}
        year = attrs.get("year")
        society = attrs.get("society")
        journal = attrs.get("journal")
        specs.append(
            DocumentSpec(
                corpus_path=entry.corpus_path,
                abs_path=abs_path,
                discipline=entry.discipline,
                lang=entry.lang,
                kind=entry.kind,
                book_title=entry.book_title or entry.title,
                source_url=entry.source_url,
                license=entry.license,
                year=year if isinstance(year, int) else None,
                society=society if isinstance(society, str) else None,
                journal=journal if isinstance(journal, str) else None,
            )
        )
    logger.info("corpus scan: %d documents under %s", len(specs), base)
    return specs


@dataclass(frozen=True, slots=True)
class CatalogDiscipline:
    """One discipline group of the corpus catalog (zh/jp items mixed)."""

    name: str
    items: tuple[DocumentSpec, ...]


def _registry_stamp(domain_dir: Path = rag_loader.DOMAIN_DIR) -> tuple[int, int]:
    """Cheap change detector over the file-system registry meta files."""
    meta_files = rag_loader.iter_meta_files(domain_dir)
    latest = max((path.stat().st_mtime_ns for path in meta_files), default=0)
    index = domain_dir / "index.json"
    count = len(meta_files)
    if index.is_file():
        latest = max(latest, index.stat().st_mtime_ns)
        count += 1
    return latest, count


@lru_cache(maxsize=4)
def _catalog_cached(stamp_mtime_ns: int, stamp_count: int) -> tuple[CatalogDiscipline, ...]:
    specs = scan_corpus()
    grouped: dict[str, list[DocumentSpec]] = {}
    for spec in specs:
        grouped.setdefault(spec.discipline, []).append(spec)
    disciplines = tuple(
        CatalogDiscipline(
            name=name,
            items=tuple(
                sorted(
                    grouped[name],
                    key=lambda spec: (
                        0 if spec.lang == "zh" else 1,
                        spec.kind,
                        spec.book_title,
                    ),
                )
            ),
        )
        for name in sorted(grouped)
    )
    logger.info("corpus catalog cached: %d disciplines", len(disciplines))
    return disciplines


def corpus_catalog() -> tuple[CatalogDiscipline, ...]:
    """Discipline-grouped catalog of every registered corpus document."""
    mtime_ns, count = _registry_stamp()
    return _catalog_cached(mtime_ns, count)
