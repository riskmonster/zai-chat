"""Migrate legacy corpus manifests into rag_document meta.yaml files.

Reads the declarative sources under ``docs/textbooks/japan/`` and writes
``app/domains/rag_document/{zh,jp}/<discipline>/<discipline>.meta.yaml``
plus a regenerated ``index.json``. Idempotent: re-running produces identical
output for unchanged inputs.

Usage (from backend/):
    .venv/Scripts/python.exe scripts/migrate_rag_document.py [--check]

``--check`` verifies the registry without writing files.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import yaml

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.domains.rag_document import loader, schema  # noqa: E402
from app.domains.rag_document.catalog import scan_corpus  # noqa: E402

# Classification tables moved here from the retired medrag domain when the registry
# became the source of truth; kept as migration-tool constants only.
DISCIPLINES = frozenset(
    {
        "内科学",
        "外科学",
        "妇产科学",
        "儿科学",
        "传染病学",
        "急诊医学",
        "精神病学",
        "眼科学",
        "口腔科学",
        "皮肤病学",
        "老年医学",
        "全科医学",
        "医学影像学",
        "核医学",
        "医学心理学",
        "药理学",
        "预防医学",
        "基础医学",
        "其他",
    }
)

WIKI_DISCIPLINE: dict[str, str] = {
    "リウマチ学": "内科学",
    "免疫学": "基础医学",
    "公衆衛生": "预防医学",
    "内分泌学": "内科学",
    "内科学": "内科学",
    "分子生物学": "基础医学",
    "医学": "其他",
    "医学物理学": "医学影像学",
    "医用画像": "医学影像学",
    "医療倫理": "其他",
    "口腔外科": "口腔科学",
    "口腔外科学": "口腔科学",
    "呼吸器学": "内科学",
    "外科学": "外科学",
    "婦人科学": "妇产科学",
    "小児科学": "儿科学",
    "循環器学": "内科学",
    "感染症学": "传染病学",
    "放射線医学": "医学影像学",
    "救急医学": "急诊医学",
    "有機化学": "基础医学",
    "消化器学": "内科学",
    "生化学": "基础医学",
    "生理学": "基础医学",
    "産婦人科学": "妇产科学",
    "産科学": "妇产科学",
    "疫学": "预防医学",
    "病態生理学": "基础医学",
    "病理学": "基础医学",
    "発生学": "基础医学",
}


def _discipline_or_other(value: str) -> str:
    return value if value in DISCIPLINES else "其他"

DOMAIN_DIR = BACKEND_DIR / "app" / "domains" / "rag_document"
CORPUS = REPO_ROOT / "docs" / "textbooks"
JAPAN = CORPUS / "japan"
FETCHED = "2026-12-24"  # corpus acquisition date across manifests


def _entry(corpus_path: str, kind: str, title: str, **kw: object) -> dict:
    entry: dict[str, object] = {
        "corpus_path": corpus_path,
        "kind": kind,
        "title": title,
    }
    for key in ("textbook_ref", "source_url", "license", "fetched_at", "attrs", "note", "flags"):
        value = kw.get(key)
        if value is not None:
            entry[key] = value
    return entry


def _dump_meta(discipline: str, lang: str, entries: list[dict]) -> str:
    meta = {"discipline": discipline, "lang": lang, "entries": entries}
    schema.MetaFile.model_validate(meta)  # fail fast on schema violations
    return yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=4096)


def write_meta(layer: str, discipline: str, entries: list[dict]) -> Path:
    folder = DOMAIN_DIR / layer / discipline
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{discipline}.meta.yaml"
    path.write_text(_dump_meta(discipline, layer, entries), encoding="utf-8")
    return path


# ---------------------------------------------------------------- guidelines


def _norm_title(value: str | None) -> str:
    text = unicodedata.normalize("NFKC", value or "")
    text = re.sub(r"chapter\s*\d+.*$", "", text, flags=re.I)
    text = re.sub(r"[\s　・、，,。.．\-―ー()（）\[\]【】「」『』:：;；/／]", "", text)
    return text.lower()


def load_guidelines() -> dict[str, list[dict]]:
    manifest_path = JAPAN / "guidelines" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # minds summary index: normalized title -> local_html rel path.
    # Manifest titles carry chapter suffixes and differ in punctuation, so
    # match on normalized text with a containment fallback.
    minds_norms: list[tuple[str, str]] = []
    minds_path = JAPAN / "guidelines" / "minds-summary-index.json"
    if minds_path.is_file():
        for item in json.loads(minds_path.read_text(encoding="utf-8")):
            local = item.get("local_html")
            if not local:
                continue
            rel = f"japan/guidelines/{local.replace(chr(92), '/')}"
            minds_norms.append((_norm_title(item.get("title")), rel))

    def lookup_summary(title: str | None) -> str | None:
        norm_key = _norm_title(title)
        if not norm_key:
            return None
        for minds_key, rel in minds_norms:
            if minds_key == norm_key:
                return rel
        for minds_key, rel in minds_norms:
            shorter = min(len(norm_key), len(minds_key))
            if shorter >= 8 and (norm_key in minds_key or minds_key in norm_key):
                return rel
        return None

    by_disc: dict[str, list[dict]] = defaultdict(list)
    for f in manifest["files"]:
        course = f.get("course") or "其他"
        if "/" in course:  # '内科学/老年医学' -> primary discipline
            course = course.split("/")[0]
        discipline = _discipline_or_other(course)
        attrs = {"society": f.get("society"), "year": f.get("year")}
        summary = lookup_summary(f.get("title"))
        if summary:
            attrs["summary_html_path"] = summary
        attrs = {k: v for k, v in attrs.items() if v is not None}
        by_disc[discipline].append(
            _entry(
                f"japan/guidelines/{f['path']}",
                "guideline",
                f.get("title") or Path(f["path"]).stem,
                source_url=f.get("source"),
                license=f.get("license"),
                fetched_at=fetched_or_none(f.get("fetched")),
                attrs=attrs or None,
                note=f.get("note"),
            )
        )
    return by_disc


def fetched_or_none(value: object) -> str | None:
    if not value:
        return FETCHED
    return str(value)


# --------------------------------------------------------------------- pmda


def load_pmda() -> dict[str, list[dict]]:
    manifest_path = JAPAN / "literature" / "pmda" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = []
    for f in manifest:
        entries.append(
            _entry(
                f"japan/literature/pmda/{f['file']}",
                "drug-label",
                f.get("item") or Path(f["file"]).stem,
                source_url=f.get("url"),
                license="government-public",
                fetched_at=fetched_or_none(f.get("fetched")),
                attrs={
                    "doc_kind": f.get("kind"),
                    "item_name": f.get("item"),
                    "brand": f.get("brand"),
                    "version": f.get("version"),
                },
            )
        )
    return {"药理学": entries}


# ---------------------------------------------------------------------- niid

_NIID_SECTIONS = [
    ("IDWR", "surveillance", "IDWR"),
    ("IASR", "surveillance", "IASR"),
    ("ガイドライン", "guideline", None),
    ("感染症の話", "surveillance", "感染症の話"),
]


def _parse_md_rows(path: Path) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(set(c) <= {"-", ":", " "} for c in cells):
            continue
        rows.append(cells)
    return rows[1:] if rows else []


def load_niid() -> dict[str, list[dict]]:
    text = (JAPAN / "literature" / "niid" / "manifest.md").read_text(encoding="utf-8")
    # split into sections by '## ' headers
    sections: dict[str, str] = {}
    current: str | None = None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)(?:（|\()", line)
        if m:
            current = m.group(1).strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)

    entries: list[dict] = []
    for header, lines in sections.items():
        kind = next((k for name, k, _ in _NIID_SECTIONS if name in header), None)
        if kind is None:
            continue  # 下载失败记录 / 备注 sections carry no corpus files
        series = next((s for name, k, s in _NIID_SECTIONS if name in header and k == kind), None)
        for r in _parse_md_rows_from_lines(lines):
            if len(r) < 5:
                continue
            file_cell, title, remark, url = r[0], r[1], r[2], r[3]
            m = re.search(r"`([^`]+)`", file_cell)
            if not m:
                continue
            rel_file = m.group(1)
            attrs: dict[str, object] | None = None
            if kind == "surveillance":
                attrs = {"series": series, "issue_label": title}
            entries.append(
                _entry(
                    f"japan/literature/niid/{rel_file}",
                    kind,
                    title,
                    source_url=url if url.startswith("http") else None,
                    license="government-public",
                    fetched_at=FETCHED,
                    attrs=attrs,
                    note=remark or None,
                )
            )
    return {"传染病学": entries}


def _parse_md_rows_from_lines(lines: list[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(set(c) <= {"-", ":", " "} for c in cells):
            continue
        rows.append(cells)
    return rows[1:] if rows else []


# -------------------------------------------------------------------- ir-db


def load_ir_db() -> dict[str, list[dict]]:
    rows = _parse_md_rows(JAPAN / "literature" / "ir-db" / "manifest.md")
    by_disc: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if len(r) < 8 or not r[0].isdigit():
            continue
        _seq, discipline, file_cell, title, author, year, _src, url = r[:8]
        m = re.search(r"`([^`]+)`", file_cell)
        if not m:
            continue
        rel_file = m.group(1)
        try:
            year_int = int(year) if year.strip().isdigit() else None
        except ValueError:
            year_int = None
        by_disc[_discipline_or_other(discipline.strip())].append(
            _entry(
                f"japan/literature/ir-db/{rel_file}",
                "paper",
                title.strip(),
                source_url=url.strip() if url.strip().startswith("http") else None,
                license="journal-public",
                fetched_at=FETCHED,
                attrs={
                    "author": author.strip() or None,
                    "journal": _src.strip() or None,
                    "year": year_int,
                },
            )
        )
    return by_disc


# --------------------------------------------------------------------- wiki


def load_wiki() -> dict[str, list[dict]]:
    by_disc: dict[str, list[dict]] = defaultdict(list)
    for path in sorted((JAPAN / "wiki").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = path.stem
        m = re.search(r"^#\s+(.+)$", text, re.M)
        if m:
            title = m.group(1).strip()
        src = re.search(r"来源[:：]\s*(\S+)", text)
        discipline = _discipline_or_other(WIKI_DISCIPLINE.get(path.stem, "其他"))
        by_disc[discipline].append(
            _entry(
                f"japan/wiki/{path.name}",
                "wiki",
                title,
                source_url=src.group(1) if src else None,
                license="cc-by-sa",
                fetched_at="2026-12-24",
            )
        )
    return by_disc


# ----------------------------------------------------------------------- zh

_ZH_BOOKS = {
    # stem -> (discipline dir, title, license)
    "atlas1": ("医学影像学", "腹部影像解剖图谱", "open-source"),
    "ctzhenduanxue": ("医学影像学", "CT诊断学", "open-source"),
    "icu": ("急诊医学", "ICU主治医师手册", "open-source"),
    "immunology": ("基础医学", "免疫学（开源版）", "open-source"),
    "neikejibingjianbiezhenduanxue": ("内科学", "内科疾病鉴别诊断学", "open-source"),
    "neikejizhenxue": ("急诊医学", "急诊内科学", "open-source"),
    "pathology": ("基础医学", "病理学（开源版）", "open-source"),
    "pharmacotherapeutics": ("药理学", "临床药物治疗学", "open-source"),
    "psychiastry": ("精神病学", "精神病学（开源版）", "open-source"),
    "xindiantu1": ("内科学", "临床心电图详解与诊断", "open-source"),
    "xray": ("医学影像学", "X线读片指南", "open-source"),
}


def load_zh() -> dict[str, list[dict]]:
    by_disc: dict[str, list[dict]] = defaultdict(list)
    for path in sorted((CORPUS / "zh").rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".pdf", ".md", ".txt", ".html"}:
            continue
        if path.name.upper().startswith("README"):
            continue
        rel = path.relative_to(CORPUS / "zh")
        discipline = _discipline_or_other(rel.parts[0])
        title = _ZH_BOOKS.get(path.stem, (None, path.stem, None))[1]
        license_ = _ZH_BOOKS.get(path.stem, (None, None, "personal-study"))[2]
        by_disc[discipline].append(
            _entry(
                f"zh/{rel.as_posix()}",
                "textbook",
                title,
                textbook_ref=title,
                license=license_,
                source_url=(
                    "https://github.com/scienceasdf/medical-books"
                    if license_ == "open-source"
                    else None
                ),
                fetched_at="2026-12-26",
            )
        )
    # scanned 人卫教材 dir at corpus root
    for path in sorted(CORPUS.glob("医学免疫学-第7版/*")):
        if path.name.upper().startswith("README"):
            continue
        if path.is_file() and path.suffix.lower() in {".pdf", ".md", ".txt", ".html"}:
            by_disc["基础医学"].append(
                _entry(
                    f"医学免疫学-第7版/{path.name}",
                    "textbook",
                    "医学免疫学（第7版）" if path.suffix == ".pdf" else path.stem,
                    license="personal-study",
                    note="扫描版 PDF，待 OCR" if path.suffix == ".pdf" else None,
                    flags=["needs_ocr"] if path.suffix == ".pdf" else None,
                )
            )
    return by_disc


def _attach_book_titles(entries_map: dict[str, list[dict]]) -> None:
    """Fill ``book_title`` from the legacy catalog scan (retrieval anchor)."""
    titles = {spec.corpus_path: spec.book_title for spec in scan_corpus()}
    for entries in entries_map.values():
        for entry in entries:
            book_title = titles.get(entry["corpus_path"])
            if book_title and book_title != entry["title"]:
                entry["book_title"] = book_title


def merge(*sources: dict[str, list[dict]]) -> dict[str, list[dict]]:
    merged: dict[str, list[dict]] = defaultdict(list)
    for source in sources:
        for discipline, entries in source.items():
            merged[discipline].extend(entries)
    return dict(merged)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="verify only, do not write")
    args = parser.parse_args()

    jp_entries = merge(load_guidelines(), load_pmda(), load_niid(), load_ir_db(), load_wiki())
    zh_entries = load_zh()
    _attach_book_titles(jp_entries)
    _attach_book_titles(zh_entries)

    written: list[Path] = []
    if not args.check:
        for discipline, entries in sorted(jp_entries.items()):
            written.append(write_meta("jp", discipline, entries))
        for discipline, entries in sorted(zh_entries.items()):
            written.append(write_meta("zh", discipline, entries))
        # regenerate index.json
        scan_result = loader.scan(DOMAIN_DIR)
        index = loader.build_index(scan_result, "docs/textbooks")
        (DOMAIN_DIR / "index.json").write_text(
            json.dumps(index.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    total = sum(len(v) for v in jp_entries.values()) + sum(len(v) for v in zh_entries.values())
    print(
        f"jp disciplines={len(jp_entries)} zh disciplines={len(zh_entries)} total_entries={total}"
    )
    for layer, entries_map in (("jp", jp_entries), ("zh", zh_entries)):
        for discipline in sorted(entries_map):
            print(f"  {layer}/{discipline}: {len(entries_map[discipline])}")
    if args.check:
        issues = loader.verify_index(loader.load_index(DOMAIN_DIR), loader.scan(DOMAIN_DIR))
        for issue in issues:
            print(f"[{issue.severity}] {issue.path}: {issue.message}")


if __name__ == "__main__":
    main()
