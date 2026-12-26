"""Migrate the medrag corpus from ``docs/textbooks/`` to ``shared_documents/``.

Target layout (content repository, gitignored, not deployed)::

    backend/shared_documents/
    ├── zh|jp/<discipline>/<kind>/<file>   # registered corpus
    ├── _derived/guideline-summary/        # generated HTML summaries
    └── _quarantine/<original-path>        # work files / unregistered files

``corpus_path`` values are rewritten everywhere they are the join key:
``*.meta.yaml`` entries, ``index.json``, ``rag_documents.corpus_path``,
``corpus_items.corpus_path``, ``corpus_item_guideline.summary_html_path``
and ``rag_chunks.meta->>'corpus_path'``.

Usage (from backend/):
    .venv/Scripts/python.exe scripts/migrate_shared_documents.py            # plan
    .venv/Scripts/python.exe scripts/migrate_shared_documents.py --apply    # move + rewrite
    .venv/Scripts/python.exe scripts/migrate_shared_documents.py --db       # rewrite DB
    .venv/Scripts/python.exe scripts/migrate_shared_documents.py --apply --db
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import shutil
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.domains.rag_document import loader, schema  # noqa: E402

OLD_CORPUS = REPO_ROOT / "docs" / "textbooks"
NEW_CORPUS = BACKEND_DIR / "shared_documents"
DOMAIN_DIR = BACKEND_DIR / "app" / "domains" / "rag_document"
MAP_DIR = REPO_ROOT / "backups"
MAP_GLOB = "corpus-path-map-*.json"

# Leading path segments dropped from the old corpus_path to obtain the
# ``<rest>`` part of ``<layer>/<discipline>/<kind>/<rest>``.
_PREFIX_DROP: tuple[tuple[str, int], ...] = (
    ("japan/guidelines/", 3),  # japan/guidelines/<disc>/<file>
    ("japan/literature/pmda/", 3),  # .../pmda/<doc-kind>/<file>
    ("japan/literature/niid/", 3),  # .../niid/<series>/<file>
    ("japan/literature/ir-db/", 4),  # .../ir-db/<disc>/<file>
    ("japan/books/", 2),
    ("japan/wiki/", 2),
    ("zh/", 2),  # zh/<disc>/<file>
    ("医学免疫学-第7版/", 1),
)

SUMMARY_PREFIX = "japan/guidelines/summary-html/"
SUMMARY_TARGET = "_derived/guideline-summary/"

# Subtrees that are not corpus and stay in docs/textbooks.
STAY_PREFIXES = ("japan/tools/", "rag/")


def _drop_prefix(corpus_path: str) -> list[str]:
    for prefix, drop in _PREFIX_DROP:
        if corpus_path.startswith(prefix):
            parts = corpus_path.split("/")
            return parts[drop:]
    raise ValueError(f"unrecognized corpus_path prefix: {corpus_path}")


def new_corpus_path(entry: loader.LoadedEntry) -> str:
    rest = "/".join(_drop_prefix(entry.corpus_path))
    return f"{entry.layer}/{entry.discipline}/{entry.kind}/{rest}"


def new_summary_path(old: str) -> str:
    return SUMMARY_TARGET + old[len(SUMMARY_PREFIX) :]


@dataclass(slots=True)
class Move:
    old_rel: str
    new_rel: str


@dataclass(slots=True)
class Plan:
    moves: list[Move]
    derived: list[Move]
    quarantine: list[Move]
    skipped: list[str]
    path_map: dict[str, str]
    summary_map: dict[str, str]
    missing_sources: list[str]
    collisions: list[str]
    uncovered_files: list[str]


def build_plan() -> Plan:
    result = loader.scan(DOMAIN_DIR)
    if result.has_errors:
        for issue in result.issues:
            if issue.severity == "error":
                print(f"[registry-error] {issue.path}: {issue.message}")
        raise SystemExit("registry has errors; fix before migrating")

    entries = result.entries
    path_map: dict[str, str] = {}
    summary_map: dict[str, str] = {}
    seen_new: dict[str, str] = {}
    collisions: list[str] = []
    moves: list[Move] = []
    missing_sources: list[str] = []

    for entry in entries:
        new_path = new_corpus_path(entry)
        if entry.corpus_path in path_map:
            raise SystemExit(f"duplicate old corpus_path: {entry.corpus_path}")
        path_map[entry.corpus_path] = new_path
        if new_path in seen_new:
            collisions.append(f"{seen_new[new_path]} <-> {entry.corpus_path} -> {new_path}")
        seen_new[new_path] = entry.corpus_path
        old_abs = OLD_CORPUS / entry.corpus_path
        if not old_abs.is_file():
            missing_sources.append(entry.corpus_path)
        moves.append(Move(entry.corpus_path, new_path))
        attrs = entry.attrs or {}
        summary = attrs.get("summary_html_path")
        if isinstance(summary, str) and summary.startswith(SUMMARY_PREFIX):
            summary_map[summary] = new_summary_path(summary)

    # Classify every file on disk under the old corpus root.
    derived: list[Move] = []
    quarantine: list[Move] = []
    skipped: list[str] = []
    uncovered: list[str] = []
    covered = set(path_map)
    for dirpath, dirnames, filenames in os.walk(OLD_CORPUS):
        dirnames[:] = [
            d
            for d in dirnames
            if not (Path(dirpath, d).relative_to(OLD_CORPUS).as_posix() + "/").startswith(
                STAY_PREFIXES
            )
        ]
        for name in filenames:
            abs_path = Path(dirpath) / name
            rel = abs_path.relative_to(OLD_CORPUS).as_posix()
            if any(rel.startswith(p) for p in STAY_PREFIXES):
                skipped.append(rel)
                continue
            if rel in covered:
                continue
            if rel.startswith(SUMMARY_PREFIX):
                derived.append(Move(rel, new_summary_path(rel)))
            else:
                quarantine.append(Move(rel, f"_quarantine/{rel}"))
                uncovered.append(rel)

    return Plan(
        moves=moves,
        derived=derived,
        quarantine=quarantine,
        skipped=skipped,
        path_map=path_map,
        summary_map=summary_map,
        missing_sources=missing_sources,
        collisions=collisions,
        uncovered_files=uncovered,
    )


def _move_file(old_abs: Path, new_abs: Path) -> None:
    new_abs.parent.mkdir(parents=True, exist_ok=True)
    if new_abs.exists():
        raise FileExistsError(f"target already exists: {new_abs}")
    shutil.move(str(old_abs), str(new_abs))


def apply_plan(plan: Plan) -> None:
    NEW_CORPUS.mkdir(parents=True, exist_ok=True)
    for move in plan.moves + plan.derived + plan.quarantine:
        old_abs = OLD_CORPUS / move.old_rel
        if not old_abs.is_file():
            continue
        _move_file(old_abs, NEW_CORPUS / move.new_rel)

    _rewrite_meta_files(plan)
    _rebuild_index()
    _prune_empty_dirs()
    _write_map(plan)


def _rewrite_meta_files(plan: Plan) -> None:
    for record in loader.scan(DOMAIN_DIR).files:
        meta = yaml.safe_load(record.path.read_text(encoding="utf-8"))
        changed = False
        for entry in meta["entries"]:
            old = entry["corpus_path"]
            new = plan.path_map.get(old)
            if new is None:
                raise SystemExit(f"{record.path}: unmapped corpus_path {old}")
            if new != old:
                entry["corpus_path"] = new
                changed = True
            attrs = entry.get("attrs")
            if isinstance(attrs, dict):
                summary = attrs.get("summary_html_path")
                if isinstance(summary, str) and summary in plan.summary_map:
                    attrs["summary_html_path"] = plan.summary_map[summary]
                    changed = True
        if changed:
            schema.MetaFile.model_validate(meta)
            record.path.write_text(
                yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=4096),
                encoding="utf-8",
            )


def _rebuild_index() -> None:
    scan_result = loader.scan(DOMAIN_DIR)
    index = loader.build_index(scan_result, "/app/shared_documents")
    (DOMAIN_DIR / "index.json").write_text(
        json.dumps(index.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _prune_empty_dirs() -> None:
    for dirpath, _dirnames, _filenames in os.walk(OLD_CORPUS, topdown=False):
        current = Path(dirpath)
        rel = current.relative_to(OLD_CORPUS).as_posix()
        if rel in {"", "."}:
            continue
        if any(rel == p.rstrip("/") or rel.startswith(p) for p in STAY_PREFIXES):
            continue
        with contextlib.suppress(OSError):
            current.rmdir()


def _write_map(plan: Plan) -> None:
    MAP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    target = MAP_DIR / f"corpus-path-map-{stamp}.json"
    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "old_corpus_root": OLD_CORPUS.relative_to(REPO_ROOT).as_posix(),
        "new_corpus_root": NEW_CORPUS.relative_to(REPO_ROOT).as_posix(),
        "corpus_paths": plan.path_map,
        "summary_html_paths": plan.summary_map,
    }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"map written: {target.relative_to(REPO_ROOT).as_posix()}")


def latest_map() -> Path:
    maps = sorted(MAP_DIR.glob(MAP_GLOB))
    if not maps:
        raise SystemExit("no corpus-path-map-*.json under backups/; run --apply first")
    return maps[-1]


async def apply_db_updates(payload: dict) -> None:
    import asyncpg

    path_map: dict[str, str] = payload["corpus_paths"]
    summary_map: dict[str, str] = payload["summary_html_paths"]

    env = {
        line.split("=", 1)[0]: line.split("=", 1)[1].strip()
        for line in (BACKEND_DIR / ".env").read_text(encoding="utf-8").splitlines()
        if "=" in line and not line.startswith("#")
    }
    dsn = env["DATABASE_URL"].replace("postgresql+asyncpg://", "postgresql://")

    conn = await asyncpg.connect(dsn)
    try:
        async with conn.transaction():
            for old, new in path_map.items():
                await conn.execute(
                    "UPDATE rag_documents SET corpus_path=$2, updated_at=now() "
                    "WHERE corpus_path=$1",
                    old,
                    new,
                )
                await conn.execute(
                    "UPDATE corpus_items SET corpus_path=$2, updated_at=now() "
                    "WHERE corpus_path=$1",
                    old,
                    new,
                )
                await conn.execute(
                    "UPDATE rag_chunks SET meta = jsonb_set(meta, '{corpus_path}', "
                    "to_jsonb($2::text), false) WHERE meta->>'corpus_path' = $1",
                    old,
                    new,
                )
            for old, new in summary_map.items():
                await conn.execute(
                    "UPDATE corpus_item_guideline SET summary_html_path=$2 "
                    "WHERE summary_html_path=$1",
                    old,
                    new,
                )
            unmapped = await conn.fetch(
                "SELECT corpus_path FROM rag_documents WHERE corpus_path <> ALL($1::text[])",
                list(path_map.values()),
            )
    finally:
        await conn.close()
    print(f"db path rewrite done ({len(path_map)} paths, {len(summary_map)} summaries)")
    if unmapped:
        print(f"[warn] rag_documents rows not covered by map: {len(unmapped)}")
        for row in unmapped[:10]:
            print(f"  {row['corpus_path']}")

    await _refresh_and_clean_collections()


async def _refresh_and_clean_collections() -> None:
    from sqlalchemy import select

    from app.db.models.rag_document import CorpusCollection
    from app.db.session import async_session_factory
    from app.domains.rag_document import service

    async with async_session_factory() as session:
        report = await service.refresh_metadata(session)
        print(
            f"refresh_metadata: scanned={report.scanned_entries} created={report.created} "
            f"updated={report.updated} unchanged={report.unchanged} "
            f"missing={len(report.missing_files)}"
        )
        if report.missing_files:
            for path in report.missing_files[:10]:
                print(f"  [missing] {path}")

        result = loader.scan(DOMAIN_DIR)
        keep = {service.collection_for(e.corpus_path).key for e in result.entries}
        keep.add(service.OTHER_COLLECTION.key)
        stale = (
            await session.execute(
                select(CorpusCollection).where(CorpusCollection.key.notin_(keep))
            )
        ).scalars().all()
        for row in stale:
            await session.delete(row)
        await session.commit()
        print(f"collections refreshed; removed stale: {[r.key for r in stale]}")


def print_plan(plan: Plan) -> None:
    print(f"entries={len(plan.moves)} derived={len(plan.derived)} "
          f"quarantine={len(plan.quarantine)} skipped={len(plan.skipped)}")
    print(f"missing_sources={len(plan.missing_sources)} "
          f"collisions={len(plan.collisions)} uncovered={len(plan.uncovered_files)}")
    for item in plan.collisions:
        print(f"  [collision] {item}")
    for item in plan.missing_sources[:10]:
        print(f"  [missing] {item}")
    for item in plan.uncovered_files[:20]:
        print(f"  [quarantine] {item}")
    if len(plan.uncovered_files) > 20:
        print(f"  ... and {len(plan.uncovered_files) - 20} more")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="move files and rewrite registry")
    parser.add_argument("--db", action="store_true", help="rewrite DB corpus_path values")
    parser.add_argument("--map", type=Path, default=None, help="path-map json for --db")
    args = parser.parse_args()

    def run_db() -> None:
        map_path = args.map or latest_map()
        payload = json.loads(map_path.read_text(encoding="utf-8"))
        asyncio.run(apply_db_updates(payload))

    if args.db and not args.apply:
        run_db()
        return

    plan = build_plan()
    print_plan(plan)
    if plan.collisions:
        raise SystemExit("path collisions detected; aborting")

    if args.apply:
        apply_plan(plan)
        print("apply done")
    if args.db:
        run_db()


if __name__ == "__main__":
    main()
