"""Unit tests for the rag_document corpus catalog over rag_document."""

import dataclasses
from pathlib import Path

import pytest

from app.domains.rag_document import catalog

META_YAML = """\
discipline: 内科学
lang: jp
entries:
  - corpus_path: japan/guidelines/内科学/gl2024.pdf
    kind: guideline
    title: 高血圧治療ガイドライン2024
    book_title: gl2024
    source_url: https://example.com/gl
    license: society-public
    attrs:
      society: 日本高血圧学会
      year: 2024
  - corpus_path: japan/wiki/内科学.md
    kind: wiki
    title: 内科学
    license: cc-by-sa
  - corpus_path: japan/guidelines/内科学/missing.pdf
    kind: guideline
    title: 欠落ファイル
"""


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    domain = tmp_path / "domain" / "jp" / "内科学"
    domain.mkdir(parents=True)
    (domain / "内科学.meta.yaml").write_text(META_YAML, encoding="utf-8")
    (domain.parent.parent / "index.json").write_text(
        '{"schema_version": 1, "corpus_root": "docs/textbooks", "disciplines": []}\n',
        encoding="utf-8",
    )
    corpus = tmp_path / "corpus"
    target = corpus / "japan" / "guidelines" / "内科学"
    target.mkdir(parents=True)
    (target / "gl2024.pdf").write_bytes(b"%PDF-1.5 fake")
    wiki = corpus / "japan" / "wiki"
    wiki.mkdir(parents=True)
    (wiki / "内科学.md").write_text("# 内科学", encoding="utf-8")
    return corpus, domain.parent.parent


def test_scan_corpus_maps_registry_entries(tmp_path: Path) -> None:
    corpus, domain = _fixture(tmp_path)

    specs = catalog.scan_corpus(corpus, domain_dir=domain)

    assert len(specs) == 2  # missing.pdf skipped
    by_path = {spec.corpus_path: spec for spec in specs}
    gl = by_path["japan/guidelines/内科学/gl2024.pdf"]
    assert gl.lang == "ja"
    assert gl.kind == "guideline"
    assert gl.discipline == "内科学"
    assert gl.book_title == "gl2024"
    assert gl.source_url == "https://example.com/gl"
    assert gl.year == 2024
    assert gl.society == "日本高血圧学会"
    assert gl.abs_path == corpus / "japan/guidelines/内科学/gl2024.pdf"
    wiki = by_path["japan/wiki/内科学.md"]
    assert wiki.book_title == "内科学"  # falls back to title


def test_scan_corpus_book_title_falls_back_to_title(tmp_path: Path) -> None:
    corpus, domain = _fixture(tmp_path)
    specs = catalog.scan_corpus(corpus, domain_dir=domain)
    assert all(spec.book_title for spec in specs)


def test_scan_corpus_raises_on_registry_errors(tmp_path: Path) -> None:
    corpus, domain = _fixture(tmp_path)
    meta = domain / "jp" / "内科学" / "内科学.meta.yaml"
    meta.write_text("discipline: 外科学\nlang: jp\nentries: []\n", encoding="utf-8")

    with pytest.raises(ValueError, match="registry invalid"):
        catalog.scan_corpus(corpus, domain_dir=domain)


def test_corpus_catalog_groups_specs_by_discipline(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    corpus, domain = _fixture(tmp_path)
    specs = catalog.scan_corpus(corpus, domain_dir=domain)
    monkeypatch.setattr(catalog, "scan_corpus", lambda: specs)
    monkeypatch.setattr(catalog, "_registry_stamp", lambda: (1, 2))

    disciplines = catalog.corpus_catalog()

    assert [d.name for d in disciplines] == ["内科学"]
    items = disciplines[0].items
    assert {item.corpus_path for item in items} == {
        "japan/guidelines/内科学/gl2024.pdf",
        "japan/wiki/内科学.md",
    }
    by_path = {item.corpus_path: item for item in items}
    gl = by_path["japan/guidelines/内科学/gl2024.pdf"]
    assert gl.year == 2024
    assert gl.society == "日本高血圧学会"


def test_corpus_catalog_sorts_zh_first_then_kind(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    corpus, domain = _fixture(tmp_path)
    specs = catalog.scan_corpus(corpus, domain_dir=domain)
    # Give one spec a zh lang so ordering is observable.
    zh = dataclasses.replace(specs[0], lang="zh", corpus_path="china/x.md")
    monkeypatch.setattr(catalog, "scan_corpus", lambda: [zh, *specs[1:]])
    monkeypatch.setattr(catalog, "_registry_stamp", lambda: (2, 3))

    disciplines = catalog.corpus_catalog()

    langs = [item.lang for item in disciplines[0].items]
    assert langs[0] == "zh"
