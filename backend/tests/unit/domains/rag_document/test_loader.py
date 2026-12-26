"""Unit tests for rag_document loader (filesystem registry scan)."""

from pathlib import Path

from app.domains.rag_document import loader


def _write_meta(root: Path, layer: str, discipline: str, body: str) -> Path:
    directory = root / layer / discipline
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{discipline}.meta.yaml"
    path.write_text(body, encoding="utf-8")
    return path


META_YAML = """\
discipline: 内科学
lang: jp
entries:
  - corpus_path: japan/guidelines/内科学/gl2024.pdf
    kind: guideline
    title: 高血圧治療ガイドライン2024
    attrs:
      society: 日本高血圧学会
      year: 2024
    source_url: https://example.com/gl
    license: society-public
    fetched_at: "2026-12-24"
  - corpus_path: japan/wiki/内科学.md
    kind: wiki
    title: 内科学
    license: cc-by-sa
"""


def test_scan_collects_entries(tmp_path: Path) -> None:
    _write_meta(tmp_path, "jp", "内科学", META_YAML)

    result = loader.scan(tmp_path)

    assert not result.has_errors
    assert len(result.files) == 1
    record = result.files[0]
    assert record.discipline == "内科学"
    assert record.layer == "jp"
    assert record.entry_count == 2
    assert record.kinds == ("guideline", "wiki")
    entry = record.entries[0]
    assert entry.lang == "ja"
    assert entry.kind == "guideline"
    assert entry.attrs is not None
    assert entry.attrs["society"] == "日本高血圧学会"
    assert entry.title_key == loader.normalize.title_key("高血圧治療ガイドライン2024")


def test_scan_reports_layer_mismatch(tmp_path: Path) -> None:
    _write_meta(tmp_path, "zh", "内科学", META_YAML.replace("lang: jp", "lang: jp"))
    # file sits under zh/ but declares lang: jp -> error
    result = loader.scan(tmp_path)
    assert result.has_errors
    assert any("lang" in issue.message for issue in result.issues)


def test_scan_reports_discipline_mismatch(tmp_path: Path) -> None:
    _write_meta(
        tmp_path,
        "jp",
        "内科学",
        "discipline: 外科学\nlang: jp\nentries: []\n",
    )
    result = loader.scan(tmp_path)
    assert result.has_errors
    assert any("discipline" in issue.message for issue in result.issues)


def test_build_and_verify_index(tmp_path: Path) -> None:
    _write_meta(tmp_path, "jp", "内科学", META_YAML)
    result = loader.scan(tmp_path)
    index = loader.build_index(result, "docs/textbooks")

    assert index.schema_version == 1
    assert index.corpus_root == "docs/textbooks"
    assert len(index.disciplines) == 1
    assert index.disciplines[0].sha256 == result.files[0].sha256

    issues = loader.verify_index(index, result)
    assert issues == []

    # tamper: change file content -> sha mismatch
    meta_path = tmp_path / "jp" / "内科学" / "内科学.meta.yaml"
    meta_path.write_text(META_YAML + "\n# comment\n", encoding="utf-8")
    result2 = loader.scan(tmp_path)
    issues2 = loader.verify_index(index, result2)
    assert any(i.severity == "error" for i in issues2)


def test_check_corpus_paths(tmp_path: Path) -> None:
    _write_meta(tmp_path, "jp", "内科学", META_YAML)
    result = loader.scan(tmp_path)
    corpus = tmp_path / "corpus"
    (corpus / "japan/guidelines/内科学").mkdir(parents=True)
    (corpus / "japan/guidelines/内科学/gl2024.pdf").write_bytes(b"pdf")
    (corpus / "japan/wiki").mkdir(parents=True)
    (corpus / "japan/wiki/内科学.md").write_text("# x", encoding="utf-8")

    missing, present = loader.check_corpus_paths(result.entries, corpus)
    assert missing == []
    assert len(present) == 2
