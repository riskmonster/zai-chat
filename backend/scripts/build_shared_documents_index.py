"""Build ``shared_documents/index.yaml`` — the corpus directory index.

Scans ``backend/shared_documents/`` and writes a YAML index describing the
``<layer>/<discipline>/<kind>/`` tree (file lists + byte sizes), plus summary
sections for ``_derived/`` and ``_quarantine/``. The authoritative per-file
metadata stays in ``app/domains/rag_document/``; this index is for browsing
and tooling.

Usage (from backend/):
    .venv/Scripts/python.exe scripts/build_shared_documents_index.py [--check]
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
CORPUS = BACKEND_DIR / "shared_documents"
INDEX_PATH = CORPUS / "index.yaml"
LAYERS = ("zh", "jp")
GENERATED_BY = "scripts/build_shared_documents_index.py"


def _scan_dir(path: Path) -> dict:
    files = sorted(
        (p.relative_to(path).as_posix(), p.stat().st_size)
        for p in path.rglob("*")
        if p.is_file()
    )
    return {
        "file_count": len(files),
        "total_bytes": sum(size for _name, size in files),
        "files": [name for name, _size in files],
    }


def build_index() -> dict:
    corpus: dict[str, dict] = {}
    derived: dict[str, dict] = {}
    quarantine: dict[str, dict] = {}

    for layer in LAYERS:
        layer_dir = CORPUS / layer
        if not layer_dir.is_dir():
            continue
        disciplines: dict[str, dict] = {}
        for disc_dir in sorted(p for p in layer_dir.iterdir() if p.is_dir()):
            kinds: dict[str, dict] = {}
            for kind_dir in sorted(p for p in disc_dir.iterdir() if p.is_dir()):
                kinds[kind_dir.name] = _scan_dir(kind_dir)
            direct_files = [
                p.name for p in disc_dir.iterdir() if p.is_file()
            ]
            disciplines[disc_dir.name] = {
                "kinds": kinds,
                "file_count": sum(k["file_count"] for k in kinds.values())
                + len(direct_files),
                "total_bytes": sum(k["total_bytes"] for k in kinds.values())
                + sum(p.stat().st_size for p in disc_dir.iterdir() if p.is_file()),
            }
            if direct_files:
                disciplines[disc_dir.name]["loose_files"] = sorted(direct_files)
        corpus[layer] = disciplines

    derived_dir = CORPUS / "_derived"
    if derived_dir.is_dir():
        for child in sorted(p for p in derived_dir.iterdir() if p.is_dir()):
            derived[child.name] = _scan_dir(child)

    quarantine_dir = CORPUS / "_quarantine"
    if quarantine_dir.is_dir():
        for child in sorted(p for p in quarantine_dir.rglob("*")):
            if child.is_dir() and child.parent == quarantine_dir:
                quarantine[child.relative_to(quarantine_dir).as_posix()] = _scan_dir(child)
        loose = [p.name for p in quarantine_dir.iterdir() if p.is_file()]
        if loose:
            quarantine["."] = {
                "file_count": len(loose),
                "total_bytes": sum(
                    p.stat().st_size for p in quarantine_dir.iterdir() if p.is_file()
                ),
                "files": sorted(loose),
            }

    return {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "generated_by": GENERATED_BY,
        "root": "/app/shared_documents",
        "layout": "<layer>/<discipline>/<kind>/<file> ; layer in {zh, jp}",
        "corpus": corpus,
        "derived": derived,
        "quarantine": quarantine,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="diff without writing")
    args = parser.parse_args()

    index = build_index()
    text = yaml.safe_dump(index, allow_unicode=True, sort_keys=False, width=4096)
    if args.check:
        current = INDEX_PATH.read_text(encoding="utf-8") if INDEX_PATH.is_file() else ""

        def strip_stamp(content: str) -> str:
            return "\n".join(
                line for line in content.splitlines() if not line.startswith("generated_at:")
            )

        if strip_stamp(current) != strip_stamp(text):
            print("index.yaml is stale; run without --check")
            sys.exit(1)
        print("index.yaml is up to date")
        return
    INDEX_PATH.write_text(text, encoding="utf-8")
    total = sum(
        kind["file_count"]
        for layer in index["corpus"].values()
        for disc in layer.values()
        for kind in disc["kinds"].values()
    )
    print(f"wrote {INDEX_PATH.relative_to(REPO_ROOT).as_posix()} corpus_files={total}")


if __name__ == "__main__":
    main()
