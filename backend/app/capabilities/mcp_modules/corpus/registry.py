"""Corpus registry access: scan caching, path membership and file lookup.

``catalog.scan_corpus`` is the single source of truth for corpus metadata;
its result is cached on the registry modification stamp so repeated tool
calls stay cheap. The stamp mirrors ``rag_document.loader.iter_meta_files``
(``*.meta.{yaml,yml,json}`` under the zh//jp layers) plus ``index.json``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.domains.rag_document import catalog
from app.domains.rag_document import loader as rag_loader

from .parsers import SUPPORTED_SUFFIXES

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class CorpusFile:
    corpus_path: str
    abs_path: Path
    discipline: str
    lang: str
    kind: str
    title: str


@dataclass(frozen=True, slots=True)
class CorpusIndex:
    """Cached registry snapshot.

    ``files`` holds parseable entries used for ranking/rendering;
    ``paths`` holds every registered ``corpus_path`` (any suffix) for
    membership checks.
    """

    files: tuple[CorpusFile, ...]
    paths: frozenset[str]


def registry_stamp(domain_dir: Path = rag_loader.DOMAIN_DIR) -> tuple[int, int]:
    """Cheap change detector mirroring the loader's meta-file discovery."""
    meta_files = rag_loader.iter_meta_files(domain_dir)
    latest = 0
    for meta in meta_files:
        latest = max(latest, meta.stat().st_mtime_ns)
    count = len(meta_files)
    index = domain_dir / "index.json"
    if index.is_file():
        latest = max(latest, index.stat().st_mtime_ns)
        count += 1
    return latest, count


@lru_cache(maxsize=4)
def _scan_cached(stamp_mtime_ns: int, stamp_count: int) -> CorpusIndex:
    specs = catalog.scan_corpus()
    files = tuple(
        CorpusFile(
            corpus_path=spec.corpus_path,
            abs_path=spec.abs_path,
            discipline=spec.discipline,
            lang=spec.lang,
            kind=spec.kind,
            title=spec.book_title or spec.abs_path.stem,
        )
        for spec in specs
        if spec.suffix in SUPPORTED_SUFFIXES
    )
    paths = frozenset(spec.corpus_path for spec in specs)
    logger.info("corpus registry scan cached: %d files", len(files))
    return CorpusIndex(files=files, paths=paths)


def iter_corpus_files() -> tuple[CorpusFile, ...]:
    """All parseable registered corpus files, cached on registry mtime."""
    mtime_ns, count = registry_stamp()
    return _scan_cached(mtime_ns, count).files


def registered_corpus_paths() -> frozenset[str]:
    """Every registered ``corpus_path`` regardless of suffix."""
    mtime_ns, count = registry_stamp()
    return _scan_cached(mtime_ns, count).paths


def find_corpus_file(corpus_path: str) -> CorpusFile | None:
    """Look up a parseable corpus file by its registry-relative path."""
    for item in iter_corpus_files():
        if item.corpus_path == corpus_path:
            return item
    return None


def available_disciplines(lang: str | None = None) -> list[tuple[str, int]]:
    """``(discipline, file_count)`` pairs, optionally filtered by lang."""
    counts: dict[str, int] = {}
    for item in iter_corpus_files():
        if lang and item.lang != lang:
            continue
        counts[item.discipline] = counts.get(item.discipline, 0) + 1
    return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
