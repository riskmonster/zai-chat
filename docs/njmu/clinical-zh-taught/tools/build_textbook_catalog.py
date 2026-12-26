# -*- coding: utf-8 -*-
"""Build structured textbook catalog from NJMU catalog markdown tables.

Inputs : catalog/textbooks/第01..08学期.md  (zh textbook rows, rich metadata)
         catalog/textbooks/中日教材对照表.md (course x zh x ja mapping)
Output : catalog/textbooks/textbook-catalog.json

Regenerate: python docs/njmu/clinical-zh-taught/tools/build_textbook_catalog.py
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TB_DIR = ROOT / "catalog" / "textbooks"
OUT = TB_DIR / "textbook-catalog.json"

SEMESTER_ACADEMIC = {
    "01": ("2023-2024", 1), "02": ("2023-2024", 2),
    "03": ("2024-2025", 1), "04": ("2024-2025", 2),
    "05": ("2025-2026", 1), "06": ("2025-2026", 2),
    "07": ("2026-2027", 1), "08": ("2026-2027", 2),
}


def norm(text: str) -> str:
    """Normalize a course/textbook name for fuzzy matching."""
    t = unicodedata.normalize("NFKC", text)
    t = t.replace("《", "").replace("》", "").replace("（", "(").replace("）", ")")
    t = re.sub(r"[\s\-—_:：,，、。·/／]+", "", t)
    return t.lower()


def course_key(text: str) -> str:
    """Aggressive key: strip parenthesized markers and digits for matching."""
    t = norm(text)
    t = re.sub(r"\([^)]*\)", "", t)
    t = re.sub(r"\d+", "", t)
    return t


def parse_md_table(path: Path) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(set(c) <= {"-", ":", " "} for c in cells):
            continue  # separator row
        rows.append(cells)
    if rows:
        rows = rows[1:]  # drop header
    return rows


def clean_isbn(v: str) -> str | None:
    v = v.strip().removeprefix("ISBN").removeprefix("ISBN ").strip()
    if not v or v in {"暂无", "—", "-"}:
        return None
    digits = re.sub(r"\D", "", v)
    return digits or None


def parse_semester_file(path: Path, sem: str) -> list[dict]:
    rows = parse_md_table(path)
    entries: list[dict] = []
    for r in rows:
        # column layouts: [college, course, book, isbn, author, edition, publisher, coverage]
        #                 or sem08: [seq, book, course, college, isbn, author, edition, publisher]
        if len(r) >= 8 and r[0].isdigit():
            seq, book, course, college, isbn, author, edition, publisher = r[:8]
            coverage = r[8] if len(r) > 8 else ""
        elif len(r) >= 8:
            college, course, book, isbn, author, edition, publisher, coverage = r[:8]
            seq = ""
        else:
            continue
        if not book and not course:
            continue
        entries.append({
            "semester": sem,
            "academic_year": SEMESTER_ACADEMIC[sem][0],
            "term": SEMESTER_ACADEMIC[sem][1],
            "seq": seq or None,
            "college": college or None,
            "course": course or None,
            "textbook": {
                "title": book or None,
                "isbn": clean_isbn(isbn or ""),
                "author": author or None,
                "edition": edition or None,
                "publisher": publisher or None,
            },
            "coverage": coverage or None,
            "source": "教务处教材选用计划（普通班口径）",
        })
    return entries


def parse_mapping_table() -> dict[str, list[dict]]:
    """Parse 中日教材对照表.md -> {semester: [{course, zh_text, ja_text}]}."""
    text = (TB_DIR / "中日教材对照表.md").read_text(encoding="utf-8")
    result: dict[str, list[dict]] = {}
    current_sem: str | None = None
    for line in text.splitlines():
        m = re.match(r"^###\s*第0*(\d+)学期", line)
        if m:
            current_sem = m.group(1).zfill(2)
            result.setdefault(current_sem, [])
            continue
        s = line.strip()
        if current_sem and s.startswith("|") and not set(s) <= set("|-: "):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= 3 and cells[0] not in {"课程", "---"} and not set(cells[0]) <= {"-", ":", " "}:
                if set(cells[1]) <= {"-", ":", " "}:
                    continue
                result[current_sem].append({
                    "course": cells[0], "zh_text": cells[1], "ja_text": cells[2],
                })
    return result


def split_ja_items(cell: str) -> tuple[list[dict], list[str]]:
    """Split a ja-counterpart cell into structured items + flags."""
    cell = cell.strip()
    if not cell or cell.startswith("—"):
        flags = []
        if "中国特有" in cell or "通用" in cell or "心理教育" in cell or "信息类" in cell:
            flags.append("no_ja_counterpart")
        else:
            flags.append("no_ja_counterpart")
        return [], flags
    flags: list[str] = []
    if "无统一" in cell or "无固定" in cell:
        flags.append("no_standard_textbook")
    items: list[dict] = []
    for part in re.split(r"[；;]", cell):
        part = part.strip().strip("（）()")
        if not part:
            continue
        title, _, meta = part.partition("（")
        meta = meta.rstrip(")）") if meta else ""
        item = {"title": title.strip() or part}
        if meta:
            price = re.search(r"[¥￥]\s*([\d,]+)", meta)
            if price:
                item["price_jpy"] = int(price.group(1).replace(",", ""))
            pm = re.search(r"(医学書院|南江堂|羊土社|日本医事出版社|メディック|メディカル|学研|へるす|中外|金芳堂|メヂカルフレンド社|金原出版|日本看護協会出版会|日本評論社|培風館|同友社|医歯薬出版|杏林書院|南山堂|保健同人社|メディカ出版|シーメディカル|京都府立医科大学|大阪大学|東京大学|順天堂|自治医科大学|北里大学|昭和大学|日本大学)", meta)
            if pm:
                item["publisher"] = pm.group(1)
            ed = re.search(r"第?[0-9０-９一二三四五六七八九十]+版|改訂第?[0-9０-９]+版|増補版", meta)
            if ed:
                item["edition"] = ed.group(0)
            if meta and "price_jpy" not in item and "publisher" not in item:
                item["note"] = meta.strip()
        items.append(item)
    return items, flags


def main() -> None:
    # 1) zh textbook rows per semester
    zh_rows: list[dict] = []
    for sem_dir in sorted(TB_DIR.glob("第*学期.md")):
        m = re.match(r"第(\d+)学期", sem_dir.name)
        if not m:
            continue
        sem = m.group(1)
        rows = parse_semester_file(sem_dir, sem)
        zh_rows.extend(rows)

    # 2) course-level mapping zh <-> ja
    mapping = parse_mapping_table()

    # index zh rows by (semester, course_key); semester "00" = any
    by_course: dict[tuple[str, str], list[dict]] = {}
    for r in zh_rows:
        if r["course"]:
            by_course.setdefault((r["semester"], course_key(r["course"])), []).append(r)

    def find_matches(sem: str, key: str) -> list[dict]:
        matched = by_course.get((sem, key), [])
        if matched:
            return matched
        # same-semester fuzzy contains
        cands = [k for (s, k) in by_course if s == sem and key and (key in k or k in key)]
        if len(cands) == 1:
            return by_course[(sem, cands[0])]
        # cross-semester fallback (e.g. 外科学 continues from previous semester)
        cands = [k for (s, k) in by_course if key and (key in k or k in key)]
        if len(cands) == 1:
            return by_course[(next(s for (s, k) in by_course if k == cands[0]), cands[0])]
        return []

    def dedupe_books(rows: list[dict]) -> list[dict]:
        seen: set[tuple] = set()
        books = []
        for r in rows:
            t = r["textbook"]
            sig = (t.get("title"), t.get("isbn"), t.get("edition"), t.get("publisher"))
            if sig in seen:
                continue
            seen.add(sig)
            books.append(t)
        return books

    semesters: dict[str, dict] = {}
    for sem, items in sorted(mapping.items()):
        sem_entries = []
        for it in items:
            # sem05 pseudo-row: course cell is a note, real info is the inferred list in zh_text
            if it["course"].startswith("（"):
                inferred = [c for c in re.split(r"[/、，,]", it["zh_text"]) if c and "推断" not in c and "等" not in c]
                ja_items, ja_flags = split_ja_items(it["ja_text"])
                for name in inferred:
                    sem_entries.append({
                        "course": name.strip("（）()等 "),
                        "zh_textbooks": [],
                        "matched_course_names": [],
                        "zh_source_rows": 0,
                        "ja_counterparts": ja_items,
                        "flags": ["inferred_no_official_plan"],
                    })
                continue
            key = course_key(it["course"])
            matched = find_matches(sem, key)
            ja_items, ja_flags = split_ja_items(it["ja_text"])
            flags = list(ja_flags)
            sem_entries.append({
                "course": it["course"],
                "zh_textbooks": dedupe_books(matched),
                "matched_course_names": sorted({r["course"] for r in matched}),
                "matched_semesters": sorted({r["semester"] for r in matched}),
                "zh_source_rows": len(matched),
                "ja_counterparts": ja_items,
                "flags": flags,
            })
        semesters[sem] = {
            "academic_year": SEMESTER_ACADEMIC[sem][0],
            "term": SEMESTER_ACADEMIC[sem][1],
            "entries": sem_entries,
        }

    # 3) zh rows not referenced by the mapping table (supplementary)
    referenced = {course_key(e["course"]) for s in semesters.values() for e in s["entries"]}
    unreferenced = [
        r for r in zh_rows
        if r["course"] and not any(
            course_key(r["course"]) == k or course_key(r["course"]) in k or k in course_key(r["course"])
            for k in referenced
        )
    ]

    catalog = {
        "meta": {
            "title": "南京医科大学临床医学（中文授课）2023级教材结构化目录",
            "grade": "2023",
            "major": "临床医学（中文授课）",
            "generated_by": "tools/build_textbook_catalog.py",
            "sources": [
                "catalog/textbooks/第01-08学期.md（教务处教材选用计划，普通班口径）",
                "catalog/textbooks/中日教材对照表.md（Amazon.co.jp 实测日文对应）",
                "attachments/textbooks-2026-2027-sem2.xls（SIE 留学生官方公示）",
            ],
            "notes": [
                "第05学期无官网公开教材计划，条目为推断（inferred_no_official_plan）",
                "第01-04、06-07学期为教务处普通班口径，留学生实际版次以发放为准",
                "ja_counterparts 为参考对应，非我校指定用书",
            ],
        },
        "semesters": semesters,
        "unreferenced_zh_rows": unreferenced,
    }

    OUT.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    n_entries = sum(len(s["entries"]) for s in semesters.values())
    n_books = sum(len(e["zh_textbooks"]) for s in semesters.values() for e in s["entries"])
    n_ja = sum(len(e["ja_counterparts"]) for s in semesters.values() for e in s["entries"])
    unmatched = [e["course"] for s in semesters.values() for e in s["entries"] if e["zh_source_rows"] == 0]
    print(f"semesters={len(semesters)} course_entries={n_entries} zh_books={n_books} ja_items={n_ja}")
    print(f"unreferenced_zh_rows={len(unreferenced)} unmatched_courses={unmatched}")


if __name__ == "__main__":
    main()
