"""Loader for the rag_document file-system metadata registry.

Layout::

    rag_document/
    ├── index.json
    ├── zh/<discipline>/<discipline>.meta.yaml
    └── jp/<discipline>/<discipline>.meta.yaml

Everything here is pure filesystem + parsing: no DB, no network. The output
(``LoadedEntry`` records + ``ScanIssue`` diagnostics) feeds
``service.refresh_metadata`` in a later step.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from app.core.config import BACKEND_DIR
from app.domains.rag_document import normalize, schema

logger = logging.getLogger(__name__)

DOMAIN_DIR = Path(__file__).resolve().parent
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_CORPUS_ROOT = BACKEND_DIR / "shared_documents"

LAYER_DIRS = ("zh", "jp")
GENERATED_BY = "app.domains.rag_document.loader"


@dataclass(frozen=True, slots=True)
class LoadedEntry:
    """A validated meta entry resolved against its file location."""

    layer: schema.Layer  # 'zh' | 'jp'
    lang: schema.Lang  # normalized 'zh' | 'ja' | 'en'
    discipline: str
    meta_path: Path
    corpus_path: str
    kind: str
    title: str
    book_title: str | None
    title_key: str
    textbook_ref: str | None
    curriculum_ref: str | None
    source_url: str | None
    license: str | None
    fetched_at: str | None
    attrs: dict[str, Any] | None
    note: str | None
    flags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MetaFileRecord:
    """A discipline meta file plus its integrity metadata."""

    layer: schema.Layer
    discipline: str
    path: Path
    rel_path: str
    sha256: str
    entry_count: int
    kinds: tuple[str, ...]
    entries: tuple[LoadedEntry, ...]


@dataclass(slots=True)
class ScanIssue:
    """A non-fatal problem found while scanning the registry."""

    severity: str  # 'error' | 'warning'
    path: str
    message: str


def _empty_records() -> list[MetaFileRecord]:
    return []


def _empty_issues() -> list[ScanIssue]:
    return []


def _empty_str_list() -> list[str]:
    return []


@dataclass(slots=True)
class ScanResult:
    files: list[MetaFileRecord] = field(default_factory=_empty_records)
    issues: list[ScanIssue] = field(default_factory=_empty_issues)
    unclassified: list[str] = field(default_factory=_empty_str_list)

    @property
    def entries(self) -> list[LoadedEntry]:
        return [entry for record in self.files for entry in record.entries]

    @property
    def has_errors(self) -> bool:
        return any(issue.severity == "error" for issue in self.issues)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _read_meta_file(path: Path) -> schema.MetaFile:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data: object = json.loads(text)
    else:
        data = yaml.safe_load(text)
    return schema.MetaFile.model_validate(data)


def _to_loaded(meta: schema.MetaFile, meta_path: Path, layer: schema.Layer) -> list[LoadedEntry]:
    lang = schema.LAYERS[layer]
    loaded: list[LoadedEntry] = []
    for entry in meta.entries:
        attrs = (
            entry.attrs.model_dump(mode="json", exclude_none=True)
            if entry.attrs is not None
            else None
        )
        loaded.append(
            LoadedEntry(
                layer=layer,
                lang=lang,
                discipline=meta.discipline,
                meta_path=meta_path,
                corpus_path=entry.corpus_path,
                kind=entry.kind,
                title=entry.title,
                book_title=entry.book_title,
                title_key=normalize.title_key(entry.title),
                textbook_ref=entry.textbook_ref,
                curriculum_ref=entry.curriculum_ref,
                source_url=entry.source_url,
                license=entry.license,
                fetched_at=entry.fetched_at.isoformat() if entry.fetched_at is not None else None,
                attrs=attrs,
                note=entry.note,
                flags=tuple(entry.flags),
            )
        )
    return loaded


def iter_meta_files(domain_dir: Path = DOMAIN_DIR) -> list[Path]:
    """Return all ``*.meta.{yaml,yml,json}`` files under zh//jp/ layers."""
    files: list[Path] = []
    for layer in LAYER_DIRS:
        base = domain_dir / layer
        if not base.is_dir():
            continue
        files.extend(
            sorted(
                path
                for path in base.rglob("*")
                if path.is_file() and path.name.endswith((".meta.yaml", ".meta.yml", ".meta.json"))
            )
        )
    return files


def load_meta_file(
    path: Path, *, domain_dir: Path = DOMAIN_DIR
) -> tuple[schema.MetaFile, schema.Layer]:
    """Parse one meta file and validate layer/discipline against its path.

    Returns ``(MetaFile, layer)``. Raises ``ValueError`` on structural or
    location mismatches.
    """
    layer_raw = path.relative_to(domain_dir).parts[0]
    if layer_raw not in schema.LAYERS:
        raise ValueError(f"meta file outside zh/jp layers: {path}")
    layer: schema.Layer = layer_raw
    meta = _read_meta_file(path)
    expected_discipline = path.parent.name
    if meta.discipline != expected_discipline:
        raise ValueError(
            f"{path}: discipline {meta.discipline!r} != folder {expected_discipline!r}"
        )
    if meta.lang != layer:
        raise ValueError(f"{path}: lang {meta.lang!r} != layer {layer!r}")
    return meta, layer


def scan(domain_dir: Path = DOMAIN_DIR) -> ScanResult:
    """Scan the whole registry; collect records and non-fatal issues."""
    result = ScanResult()
    for path in iter_meta_files(domain_dir):
        try:
            meta, layer = load_meta_file(path, domain_dir=domain_dir)
        except (
            ValueError,
            yaml.YAMLError,
            json.JSONDecodeError,
            ValidationError,
        ) as error:
            result.issues.append(ScanIssue("error", str(path), f"load failed: {error}"))
            continue
        entries = _to_loaded(meta, path, layer)
        result.files.append(
            MetaFileRecord(
                layer=layer,
                discipline=meta.discipline,
                path=path,
                rel_path=path.relative_to(domain_dir).as_posix(),
                sha256=_sha256_file(path),
                entry_count=len(entries),
                kinds=tuple(sorted({entry.kind for entry in entries})),
                entries=tuple(entries),
            )
        )
    return result


def build_index(scan_result: ScanResult, corpus_root: str) -> schema.IndexFile:
    """Build an ``index.json`` payload from a scan result."""
    disciplines = [
        schema.IndexDiscipline(
            lang=record.layer,
            name=record.discipline,
            file=record.rel_path,
            sha256=record.sha256,
            entry_count=record.entry_count,
            kinds=list(record.kinds),
        )
        for record in scan_result.files
    ]
    return schema.IndexFile(
        schema_version=1,
        corpus_root=corpus_root,
        generated_by=GENERATED_BY,
        disciplines=disciplines,
        unclassified=scan_result.unclassified,
    )


def load_index(domain_dir: Path = DOMAIN_DIR) -> schema.IndexFile:
    """Read and validate ``index.json``."""
    index_path = domain_dir / "index.json"
    data: object = json.loads(index_path.read_text(encoding="utf-8"))
    return schema.IndexFile.model_validate(data)


def verify_index(index: schema.IndexFile, scan_result: ScanResult) -> list[ScanIssue]:
    """Diff ``index.json`` against a fresh scan; return integrity issues."""
    issues: list[ScanIssue] = []
    by_file = {record.rel_path: record for record in scan_result.files}
    indexed = {d.file: d for d in index.disciplines}
    for file_key, record in by_file.items():
        entry = indexed.get(file_key)
        if entry is None:
            issues.append(ScanIssue("warning", file_key, "meta file missing from index.json"))
            continue
        if entry.sha256 is not None and entry.sha256 != record.sha256:
            issues.append(ScanIssue("error", file_key, "sha256 mismatch vs index.json"))
        if entry.entry_count is not None and entry.entry_count != record.entry_count:
            issues.append(
                ScanIssue(
                    "error",
                    file_key,
                    f"entry_count {record.entry_count} != index {entry.entry_count}",
                )
            )
    for file_key in indexed:
        if file_key not in by_file:
            issues.append(ScanIssue("warning", file_key, "index.json entry has no meta file"))
    return issues


def check_corpus_paths(
    entries: list[LoadedEntry], corpus_root: Path
) -> tuple[list[str], list[str]]:
    """Return ``(missing, present)`` corpus paths under ``corpus_root``."""
    missing: list[str] = []
    present: list[str] = []
    for entry in entries:
        target = corpus_root / entry.corpus_path
        if target.is_file():
            present.append(entry.corpus_path)
        else:
            missing.append(entry.corpus_path)
    return missing, present


def default_corpus_root() -> Path:
    return DEFAULT_CORPUS_ROOT.resolve()
