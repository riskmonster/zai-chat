"""Tests for corpus distribution manifest/OSS sync helpers."""

import hashlib
import json
from pathlib import Path

import pytest

from app.domains.rag_document.distribution import (
    CorpusManifest,
    DistributionError,
    ManifestEntry,
    OssConfig,
    is_current,
    load_manifest,
    object_key,
    signed_url,
    sync_corpus,
)


def _entry(path: str, content: bytes) -> ManifestEntry:
    return ManifestEntry(
        path=path,
        sha256=hashlib.sha256(content).hexdigest(),
        size=len(content),
    )


_FAKE_SIGNING_KEY = "sk-test-only"


def _config() -> OssConfig:
    return OssConfig(
        bucket="test-bucket",
        endpoint="oss-cn-test.aliyuncs.com",
        access_key_id="ak",
        access_key_secret=_FAKE_SIGNING_KEY,
    )


def test_manifest_json_roundtrip(tmp_path: Path) -> None:
    manifest = CorpusManifest(
        generated_at="2026-01-01T00:00:00+00:00",
        prefix="corpus/",
        files=(_entry("jp/x/a.md", b"hello"),),
    )
    path = tmp_path / "manifest.json"
    path.write_text(manifest.to_json(), encoding="utf-8")
    loaded = load_manifest(path)
    assert loaded.files[0].path == "jp/x/a.md"
    assert loaded.files[0].sha256 == hashlib.sha256(b"hello").hexdigest()


def test_load_manifest_rejects_unknown_schema(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps({"schema_version": 99, "files": []}), encoding="utf-8"
    )
    with pytest.raises(DistributionError):
        load_manifest(path)


def test_oss_config_requires_all_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "OSS_BUCKET",
        "OSS_ENDPOINT",
        "OSS_ACCESS_KEY_ID",
        "OSS_ACCESS_KEY_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(DistributionError, match="OSS_BUCKET"):
        OssConfig.from_env()


def test_signed_url_contains_auth_params() -> None:
    url = signed_url(_config(), "corpus/jp/x/a.md")
    assert url.startswith("https://test-bucket.oss-cn-test.aliyuncs.com/")
    assert "OSSAccessKeyId=ak" in url
    assert "Expires=" in url and "Signature=" in url
    # Object key is URL-quoted but prefix preserved.
    assert "corpus%2F" not in url.split("?")[0] or "corpus/" in url


def test_object_key_uses_prefix() -> None:
    assert object_key(_config(), "zh/a/b.pdf") == "corpus/zh/a/b.pdf"


def testis_current_detects_size_and_hash(tmp_path: Path) -> None:
    target = tmp_path / "a.md"
    target.write_bytes(b"data")
    entry = _entry("a.md", b"data")
    assert is_current(target, entry)
    target.write_bytes(b"data!")
    assert not is_current(target, entry)
    assert not is_current(tmp_path / "missing.md", entry)


def test_sync_corpus_downloads_only_missing(tmp_path: Path) -> None:
    content = b"corpus-bytes"
    entry = _entry("jp/x/a.md", content)
    manifest = CorpusManifest(
        generated_at="", prefix="corpus/", files=(entry,)
    )
    root = tmp_path / "corpus"
    # Pre-seed one up-to-date file and one stale file.
    current_dir = root / "jp/x"
    current_dir.mkdir(parents=True)
    (current_dir / "a.md").write_bytes(content)
    stale = _entry("jp/x/stale.md", b"new-bytes")
    (current_dir / "stale.md").write_bytes(b"old-bytes")
    manifest = CorpusManifest(
        generated_at="",
        prefix="corpus/",
        files=(entry, stale),
    )
    fetched: list[str] = []

    def fake_fetch(url: str) -> bytes:
        fetched.append(url)
        return b"new-bytes" if "stale" in url else content

    verified, downloaded, failed = sync_corpus(
        root, manifest, _config(), fetch=fake_fetch, workers=1
    )
    assert (verified, downloaded, failed) == (1, 1, 0)
    assert len(fetched) == 1
    assert (current_dir / "stale.md").read_bytes() == b"new-bytes"


def test_sync_corpus_fully_verified_needs_no_oss_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = b"corpus-bytes"
    entry = _entry("jp/x/a.md", content)
    manifest = CorpusManifest(generated_at="", prefix="corpus/", files=(entry,))
    root = tmp_path / "corpus"
    target = root / "jp/x/a.md"
    target.parent.mkdir(parents=True)
    target.write_bytes(content)
    for name in (
        "OSS_BUCKET",
        "OSS_ENDPOINT",
        "OSS_ACCESS_KEY_ID",
        "OSS_ACCESS_KEY_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)

    verified, downloaded, failed = sync_corpus(root, manifest)
    assert (verified, downloaded, failed) == (1, 0, 0)


def test_sync_corpus_missing_file_requires_oss_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = _entry("jp/x/a.md", b"expected")
    manifest = CorpusManifest(generated_at="", prefix="corpus/", files=(entry,))
    for name in (
        "OSS_BUCKET",
        "OSS_ENDPOINT",
        "OSS_ACCESS_KEY_ID",
        "OSS_ACCESS_KEY_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(DistributionError, match="OSS_BUCKET"):
        sync_corpus(tmp_path, manifest)


def test_sync_corpus_reports_sha_mismatch(tmp_path: Path) -> None:
    entry = _entry("jp/x/a.md", b"expected")
    manifest = CorpusManifest(generated_at="", prefix="corpus/", files=(entry,))
    verified, downloaded, failed = sync_corpus(
        tmp_path,
        manifest,
        _config(),
        fetch=lambda url: b"tampered",
        workers=1,
    )
    assert (verified, downloaded, failed) == (0, 0, 1)
    assert not (tmp_path / "jp/x/a.md").exists()
