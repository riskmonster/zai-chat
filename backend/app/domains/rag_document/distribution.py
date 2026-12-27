"""Corpus distribution: manifest generation, OSS sync and upload.

The 1.6GB ``shared_documents`` corpus is distributed outside the deploy
package: a committed ``corpus-manifest.json`` (path + sha256 + size per
registered file) ships inside the image, and a one-shot ``corpus-sync``
compose service materializes the files into the ``CORPUS_ROOT`` volume
from object storage. Application code keeps consuming local paths only;
network access lives exclusively in this provisioning layer.

Object storage is Aliyun OSS (V1 signed URLs), implemented with stdlib
only — no SDK dependency. Credentials come from ``OSS_*`` env vars and are
required only when the local corpus volume is missing or stale entries
that must be downloaded; a fully verified volume syncs without them.

CLI::

    python -m app.domains.rag_document.distribution manifest   # rebuild corpus-manifest.json
    python -m app.domains.rag_document.distribution push       # upload missing objects
    python -m app.domains.rag_document.distribution sync       # materialize CORPUS_ROOT
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import urllib.parse
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

from app.domains.rag_document import catalog

logger = logging.getLogger(__name__)

MANIFEST_PATH = Path(__file__).resolve().parent / "corpus-manifest.json"
MANIFEST_SCHEMA_VERSION = 1
DEFAULT_OSS_PREFIX = "corpus/"
_SIGN_EXPIRE_SECONDS = 3600
_DOWNLOAD_WORKERS = 8
_CHUNK = 1024 * 1024


class DistributionError(RuntimeError):
    """Raised when corpus distribution configuration or transfer fails."""


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    path: str  # posix-style corpus_path relative to corpus root
    sha256: str
    size: int


@dataclass(frozen=True, slots=True)
class CorpusManifest:
    generated_at: str
    prefix: str
    files: tuple[ManifestEntry, ...]

    def to_json(self) -> str:
        payload: dict[str, Any] = {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "generated_at": self.generated_at,
            "generated_by": "app.domains.rag_document.distribution",
            "prefix": self.prefix,
            "files": [
                {"path": e.path, "sha256": e.sha256, "size": e.size}
                for e in self.files
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def build_manifest(*, prefix: str = DEFAULT_OSS_PREFIX) -> CorpusManifest:
    """Hash every registered corpus file present on disk."""
    specs = catalog.scan_corpus()
    entries: list[ManifestEntry] = []
    for spec in sorted(specs, key=lambda s: s.corpus_path):
        digest = catalog.content_hash(spec.abs_path)
        entries.append(
            ManifestEntry(
                path=spec.corpus_path,
                sha256=digest,
                size=spec.abs_path.stat().st_size,
            )
        )
    return CorpusManifest(
        generated_at=datetime.now(UTC).isoformat(),
        prefix=prefix,
        files=tuple(entries),
    )


def load_manifest(path: Path = MANIFEST_PATH) -> CorpusManifest:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != MANIFEST_SCHEMA_VERSION:
        raise DistributionError(f"unsupported manifest schema: {data.get('schema_version')}")
    files = tuple(
        ManifestEntry(path=f["path"], sha256=f["sha256"], size=int(f["size"]))
        for f in data["files"]
    )
    return CorpusManifest(
        generated_at=str(data.get("generated_at", "")),
        prefix=str(data.get("prefix", DEFAULT_OSS_PREFIX)),
        files=files,
    )


# ---------------------------------------------------------------------------
# OSS V1 signed client (stdlib only)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class OssConfig:
    bucket: str
    endpoint: str
    access_key_id: str
    access_key_secret: str
    prefix: str = DEFAULT_OSS_PREFIX

    @classmethod
    def from_env(cls) -> OssConfig:
        env = os.environ
        missing = [
            name
            for name in (
                "OSS_BUCKET",
                "OSS_ENDPOINT",
                "OSS_ACCESS_KEY_ID",
                "OSS_ACCESS_KEY_SECRET",
            )
            if not env.get(name, "").strip()
        ]
        if missing:
            raise DistributionError(f"missing OSS env vars: {', '.join(missing)}")
        return cls(
            bucket=env["OSS_BUCKET"].strip(),
            endpoint=env["OSS_ENDPOINT"].strip(),
            access_key_id=env["OSS_ACCESS_KEY_ID"].strip(),
            access_key_secret=env["OSS_ACCESS_KEY_SECRET"].strip(),
            prefix=env.get("OSS_CORPUS_PREFIX", "").strip() or DEFAULT_OSS_PREFIX,
        )

    @property
    def base_url(self) -> str:
        return f"https://{self.bucket}.{self.endpoint}"


def _sign_v1(
    config: OssConfig,
    method: str,
    object_key: str,
    *,
    expires: int,
    content_type: str = "",
    content_md5: str = "",
) -> str:
    """OSS V1 signature: base64(HMAC-SHA1(secret, stringToSign))."""
    canonical_resource = f"/{config.bucket}/{object_key}"
    string_to_sign = (
        f"{method}\n{content_md5}\n{content_type}\n{expires}\n{canonical_resource}"
    )
    digest = hmac.new(
        config.access_key_secret.encode(),
        string_to_sign.encode(),
        hashlib.sha1,
    ).digest()
    return base64.b64encode(digest).decode()


def signed_url(config: OssConfig, object_key: str, *, method: str = "GET") -> str:
    expires = int(time.time()) + _SIGN_EXPIRE_SECONDS
    signature = _sign_v1(config, method, object_key, expires=expires)
    return _object_url(config, object_key, expires=expires, signature=signature)


def _object_url(
    config: OssConfig, key: str, *, expires: int, signature: str
) -> str:
    return (
        f"{config.base_url}/{urllib.parse.quote(key)}"
        f"?OSSAccessKeyId={urllib.parse.quote(config.access_key_id)}"
        f"&Expires={expires}&Signature={urllib.parse.quote(signature)}"
    )


def object_key(config: OssConfig, corpus_path: str) -> str:
    return f"{config.prefix}{corpus_path}"


@lru_cache(maxsize=1)
def _http() -> httpx.Client:
    # Sync client shared by sync/push CLI paths; httpx.Client is
    # thread-safe for concurrent sends (ThreadPoolExecutor downloads).
    return httpx.Client(timeout=httpx.Timeout(600.0, connect=30.0))


def head_size(config: OssConfig, key: str) -> int | None:
    """Object size via a signed HEAD; ``None`` when absent."""
    expires = int(time.time()) + _SIGN_EXPIRE_SECONDS
    signature = _sign_v1(config, "HEAD", key, expires=expires)
    url = _object_url(config, key, expires=expires, signature=signature)
    try:
        resp = _http().head(url)
    except httpx.HTTPError as exc:
        raise DistributionError(f"OSS HEAD {key} failed: {exc}") from exc
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        raise DistributionError(f"OSS HEAD {key} failed: HTTP {resp.status_code}")
    return int(resp.headers.get("Content-Length", "0"))


_PUT_CONTENT_TYPE = "application/octet-stream"


def put_object(config: OssConfig, key: str, path: Path) -> None:
    expires = int(time.time()) + _SIGN_EXPIRE_SECONDS
    signature = _sign_v1(
        config, "PUT", key, expires=expires, content_type=_PUT_CONTENT_TYPE
    )
    url = _object_url(config, key, expires=expires, signature=signature)
    data = path.read_bytes()
    try:
        resp = _http().put(url, content=data, headers={"Content-Type": _PUT_CONTENT_TYPE})
    except httpx.HTTPError as exc:
        raise DistributionError(f"OSS PUT {key} failed: {exc}") from exc
    if resp.status_code not in (200, 201):
        raise DistributionError(f"OSS PUT {key} failed: HTTP {resp.status_code}")


# ---------------------------------------------------------------------------
# Sync / push
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_current(target: Path, entry: ManifestEntry) -> bool:
    if not target.is_file() or target.stat().st_size != entry.size:
        return False
    return _sha256_file(target) == entry.sha256


def _download_one(
    config: OssConfig,
    entry: ManifestEntry,
    root: Path,
    *,
    fetch: Callable[[str], bytes] | None = None,
) -> str:
    """Download one object to ``root/<path>``; returns status string."""
    target = root / entry.path
    target.parent.mkdir(parents=True, exist_ok=True)
    key = object_key(config, entry.path)
    tmp = target.with_suffix(target.suffix + ".part")
    url = signed_url(config, key)
    if fetch is None:
        try:
            with _http().stream("GET", url) as resp, tmp.open("wb") as out:
                resp.raise_for_status()
                for chunk in resp.iter_bytes(_CHUNK * 4):
                    out.write(chunk)
        except httpx.HTTPError as exc:
            tmp.unlink(missing_ok=True)
            raise DistributionError(f"OSS GET {key} failed: {exc}") from exc
    else:
        tmp.write_bytes(fetch(url))
    if _sha256_file(tmp) != entry.sha256:
        tmp.unlink(missing_ok=True)
        raise DistributionError(f"sha256 mismatch after download: {entry.path}")
    tmp.replace(target)
    return "downloaded"


def _scan_pending(
    root: Path, manifest: CorpusManifest
) -> tuple[int, list[ManifestEntry]]:
    """Split manifest entries into verified-on-disk and pending-download."""
    verified = 0
    pending: list[ManifestEntry] = []
    for entry in manifest.files:
        if is_current(root / entry.path, entry):
            verified += 1
        else:
            pending.append(entry)
    return verified, pending


def sync_corpus(
    root: Path,
    manifest: CorpusManifest,
    config: OssConfig | None = None,
    *,
    fetch: Callable[[str], bytes] | None = None,
    workers: int = _DOWNLOAD_WORKERS,
) -> tuple[int, int, int]:
    """Materialize ``root`` from OSS per manifest.

    Returns ``(verified, downloaded, failed)``. Existing files whose
    size+sha256 already match are skipped; mismatches are re-downloaded.
    Extra files under ``root`` are left untouched (registry gates access).

    ``config`` may be omitted: OSS credentials are resolved lazily and only
    when at least one manifest entry is missing or stale on disk.
    """
    verified, pending = _scan_pending(root, manifest)
    if not pending:
        return verified, 0, 0
    if config is None:
        config = OssConfig.from_env()

    downloaded = failed = 0

    def _job(entry: ManifestEntry) -> bool:
        try:
            _download_one(config, entry, root, fetch=fetch)
            return True
        except Exception:
            logger.exception("corpus sync failed: %s", entry.path)
            return False

    if pending:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(_job, pending))
        downloaded = sum(results)
        failed = len(results) - downloaded
    return verified, downloaded, failed


def push_corpus(
    manifest: CorpusManifest,
    config: OssConfig,
    root: Path,
) -> tuple[int, int]:
    """Upload manifest files missing from OSS. Returns ``(uploaded, skipped)``."""
    uploaded = skipped = 0
    for entry in manifest.files:
        key = object_key(config, entry.path)
        remote_size = head_size(config, key)
        if remote_size == entry.size:
            skipped += 1
            continue
        local = root / entry.path
        if not local.is_file():
            raise DistributionError(f"local file missing for manifest entry: {entry.path}")
        logger.info("uploading %s (%d bytes)", entry.path, entry.size)
        put_object(config, key, local)
        uploaded += 1
    return uploaded, skipped


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _cmd_manifest(args: argparse.Namespace) -> int:
    manifest = build_manifest(prefix=args.prefix)
    MANIFEST_PATH.write_text(manifest.to_json(), encoding="utf-8")
    print(f"wrote {MANIFEST_PATH} files={len(manifest.files)}")
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    manifest = load_manifest(Path(args.manifest) if args.manifest else MANIFEST_PATH)
    root = Path(args.root) if args.root else catalog.corpus_root()
    verified, downloaded, failed = sync_corpus(root, manifest)
    print(
        f"corpus sync: verified={verified} downloaded={downloaded} failed={failed}"
    )
    return 1 if failed else 0


def _cmd_push(args: argparse.Namespace) -> int:
    config = OssConfig.from_env()
    manifest = load_manifest(Path(args.manifest) if args.manifest else MANIFEST_PATH)
    root = Path(args.root) if args.root else catalog.corpus_root()
    uploaded, skipped = push_corpus(manifest, config, root)
    print(f"corpus push: uploaded={uploaded} skipped={skipped}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_manifest = sub.add_parser("manifest", help="rebuild corpus-manifest.json")
    p_manifest.add_argument("--prefix", default=DEFAULT_OSS_PREFIX)
    p_manifest.set_defaults(func=_cmd_manifest)

    for name, func in (("sync", _cmd_sync), ("push", _cmd_push)):
        p = sub.add_parser(name)
        p.add_argument("--manifest", default=None)
        p.add_argument("--root", default=None)
        p.set_defaults(func=func)

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
