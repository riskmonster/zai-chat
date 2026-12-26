"""Unit tests for rag_document mirror contract (schema + validate_mirror)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.domains.rag_document import mirror, schema
from app.domains.rag_document.loader import LoadedEntry, MetaFileRecord, ScanResult


def _entry(layer: str, discipline: str, kind: str) -> LoadedEntry:
    return LoadedEntry(
        layer=layer,  # type: ignore[arg-type]
        lang="zh" if layer == "zh" else "ja",
        discipline=discipline,
        meta_path=Path("x.meta.yaml"),
        corpus_path=f"{layer}/{discipline}/{kind}/x.pdf",
        kind=kind,
        title="t",
        book_title=None,
        title_key="t",
        textbook_ref=None,
        curriculum_ref=None,
        source_url=None,
        license=None,
        fetched_at=None,
        attrs=None,
        note=None,
        flags=(),
    )


def _scan(*entries: LoadedEntry) -> ScanResult:
    result = ScanResult()
    # validate_mirror only reads result.entries; wrap entries in one record.
    result.files.append(
        MetaFileRecord(
            layer="zh",
            discipline="x",
            path=Path("x.meta.yaml"),
            rel_path="zh/x/x.meta.yaml",
            sha256="",
            entry_count=len(entries),
            kinds=(),
            entries=tuple(entries),
        )
    )
    return result


def _mirror(**kwargs: object) -> schema.MirrorFile:
    return schema.MirrorFile.model_validate(kwargs)


def test_mirror_schema_rejects_negative_target() -> None:
    with pytest.raises(ValidationError):
        _mirror(
            schema_version=1,
            disciplines=[{"name": "内科学", "jp": {"textbook_target": -1}}],
        )


def test_mirror_schema_rejects_duplicate_discipline() -> None:
    with pytest.raises(ValidationError):
        _mirror(
            schema_version=1,
            disciplines=[{"name": "内科学"}, {"name": "内科学"}],
        )


def test_mirror_schema_rejects_unknown_kind() -> None:
    with pytest.raises(ValidationError):
        _mirror(schema_version=1, mirror_kind="magazine", disciplines=[])


def test_validate_mirror_deficit_and_missing_layer() -> None:
    spec = _mirror(
        schema_version=1,
        disciplines=[
            {"name": "内科学", "zh": {"textbook_target": 2}, "jp": {"textbook_target": 2}},
            {"name": "外科学", "zh": {"textbook_target": 0}, "jp": {"textbook_target": 0}},
        ],
    )
    result = _scan(
        _entry("zh", "内科学", "textbook"),
        _entry("jp", "内科学", "guideline"),
        _entry("jp", "未登记学科", "wiki"),
    )
    violations = mirror.validate_mirror(result, spec)
    by_key = {(v.severity, v.discipline, v.layer): v for v in violations}

    # zh textbook 1 < target 2
    assert ("gap", "内科学", "zh") in by_key
    # jp textbook 0 < target 2
    assert ("gap", "内科学", "jp") in by_key
    # 外科学 has no entries on either layer
    assert ("gap", "外科学", "zh") in by_key
    assert ("gap", "外科学", "jp") in by_key
    # unregistered discipline is an error
    assert ("error", "未登记学科", None) in by_key


def test_validate_mirror_clean_when_targets_met() -> None:
    spec = _mirror(
        schema_version=1,
        disciplines=[{"name": "内科学", "zh": {"textbook_target": 1}}],
    )
    result = _scan(_entry("zh", "内科学", "textbook"), _entry("jp", "内科学", "wiki"))
    violations = mirror.validate_mirror(result, spec)
    assert [v for v in violations if v.severity == "error"] == []
    # jp side has entries (wiki) so no missing-layer gap; textbook_target=0
    assert violations == []


def test_load_mirror_reads_repo_contract() -> None:
    spec = mirror.load_mirror()
    assert spec.schema_version == 1
    assert spec.mirror_kind == "textbook"
    assert len(spec.disciplines) >= 19
