"""JMED-DICT mini importer: Japanese medical terms with Chinese surface forms.

JMED-DICT (NAIST SIP3-D2) is a large-scale Japanese clinical terminology
dictionary whose mini edition ships ~100k disease names, ~30k drug names,
~10k body parts and ~10k test names. The Hugging Face mirror
(``sociocom/JMED-DICT_mini``) distributes it as CSV files under
``data/<sub>/<NAME>_mini.csv``; the official xlsx edition can be exported to
CSV with the same column names.

Measured coverage of the ``出現形ZH`` (Chinese) column on the 2026 mini
release: BODY/TEST ~100%, DISEASE ~10%, MEDICATION ~8% (attribute fields are
truncated after the first 10k rows per sub-dictionary). Every Chinese value
carries a C/D confidence flag (auto-estimated, not human-curated), so the
import is a *seed* glossary for the LLM extraction stage, not an authority.

The official download requires a questionnaire on
https://sip3-dict download page and cannot be fetched automatically; drop the
delivered CSV/TSV files into a local directory, then run::

    python -m app.capabilities.document.glossary.jmed_dict \
        --input-dir ./jmed-dict --output ./jmed_terms.jsonl --sqlite ./jmed_terms.db

``-1`` cells (JMED-DICT's empty marker) are treated as missing. ``*_flag``
confidence columns are captured for the Chinese column only; ``freq`` is kept
for ranking ambiguous zh -> ja candidates.
"""

import argparse
import csv
import json
import sqlite3
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

_CATEGORY_BY_FILE_MARKER = {
    "byomei": "disease",
    "byo": "disease",
    "disease": "disease",
    "iyaku": "drug",
    "drug": "drug",
    "medicine": "drug",
    "medication": "drug",
    "yaku": "drug",
    "bu": "body_part",
    "body": "body_part",
    "ken": "test",
    "test": "test",
    "exam": "test",
}

_EMPTY_MARKERS = {"", "-1", "-", "nan", "none"}


@dataclass(frozen=True, slots=True)
class TermEntry:
    term_id: str
    zh: str
    ja: str
    reading: str
    category: str
    freq: int
    zh_flag: str


class _Columns:
    def __init__(self) -> None:
        self.term_id: str | None = None
        self.zh: list[str] = []
        self.zh_flag: str | None = None
        self.ja: list[str] = []
        self.reading: list[str] = []
        self.category: list[str] = []
        self.freq: list[str] = []


def _normalize_header(header: str) -> str:
    return header.strip().lower().replace(" ", "_").replace("（", "(").replace("）", ")")


def _resolve_columns(header: Iterable[str]) -> _Columns:
    columns = _Columns()
    for index, raw in enumerate(header):
        name = _normalize_header(raw)
        position = str(index)
        if name.endswith("_flag") or "flag" in name:
            if "出現形zh" in name or name.endswith("zh_flag"):
                columns.zh_flag = position
            continue
        if name in {"id", "term_id", "entry_id"}:
            columns.term_id = position
        elif "出現形zh" in name or "chinese" in name or "中文" in name or "漢字" in name:
            columns.zh.insert(0, position)
        elif "出現形en" in name or name.endswith("_en") or name == "en":
            continue
        elif "よみ" in name or "よみがな" in name or "reading" in name or "yomi" in name:
            columns.reading.append(position)
        elif "出現形" in name or "正規形" in name or name in {"term", "ja"}:
            columns.ja.append(position)
        elif "freq" in name or "頻度" in name or "frequency" in name:
            columns.freq.append(position)
        elif "カテゴリ" in name or "category" in name or "分野" in name or "tree" in name:
            columns.category.append(position)
        elif "zh" in name:
            columns.zh.append(position)
    return columns


def _cell_value(row: list[str], columns: list[str]) -> str:
    for column in columns:
        index = int(column)
        if index < len(row):
            value = row[index].strip()
            if value and value.lower() not in _EMPTY_MARKERS:
                return value
    return ""


def _parse_freq(raw: str) -> int:
    digits = raw.replace(",", "").strip()
    try:
        return int(float(digits))
    except ValueError:
        return 0


def _category_for(path: Path, row: list[str], columns: _Columns) -> str:
    from_file = _category_for_filename(path.name)
    if from_file:
        return from_file
    return _cell_value(row, columns.category) or "unknown"


def _category_for_filename(filename: str) -> str:
    lowered = filename.lower()
    for marker, category in _CATEGORY_BY_FILE_MARKER.items():
        if marker in lowered:
            return category
    return ""


def iter_file_entries(path: Path) -> Iterator[TermEntry]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
    except csv.Error:
        dialect = csv.excel_tab
    reader = csv.reader(text.splitlines(), dialect)
    rows = iter(reader)
    header = next(rows, None)
    if header is None:
        return
    columns = _resolve_columns(header)
    fallback_id = 0
    for row in rows:
        if not row or all(not cell.strip() for cell in row):
            continue
        ja = _cell_value(row, columns.ja)
        zh = _cell_value(row, columns.zh)
        if not ja or not zh:
            continue
        term_id = (
            _cell_value(row, [columns.term_id])
            if columns.term_id is not None
            else ""
        ) or f"{path.stem}-{fallback_id}"
        fallback_id += 1
        yield TermEntry(
            term_id=term_id,
            zh=zh,
            ja=ja,
            reading=_cell_value(row, columns.reading),
            category=_category_for(path, row, columns),
            freq=_parse_freq(_cell_value(row, columns.freq)),
            zh_flag=(
                _cell_value(row, [columns.zh_flag])
                if columns.zh_flag is not None
                else ""
            ),
        )


def iter_entries(paths: Iterable[Path]) -> Iterator[TermEntry]:
    for path in sorted(paths):
        if path.suffix.lower() in {".csv", ".tsv", ".txt"}:
            yield from iter_file_entries(path)


def write_jsonl(entries: Iterable[TermEntry], output: Path) -> int:
    count = 0
    with output.open("w", encoding="utf-8") as stream:
        for entry in entries:
            stream.write(
                json.dumps(
                    {
                        "id": entry.term_id,
                        "zh": entry.zh,
                        "ja": entry.ja,
                        "reading": entry.reading,
                        "category": entry.category,
                        "freq": entry.freq,
                        "zh_flag": entry.zh_flag,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            count += 1
    return count


def import_to_sqlite(entries: Iterable[TermEntry], db_path: Path) -> int:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS jmed_terms ("
            "term_id TEXT PRIMARY KEY, zh TEXT NOT NULL, ja TEXT NOT NULL, "
            "reading TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT '', "
            "freq INTEGER NOT NULL DEFAULT 0, zh_flag TEXT NOT NULL DEFAULT '')"
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_jmed_terms_zh ON jmed_terms(zh)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_jmed_terms_ja ON jmed_terms(ja)")
        count = 0
        for entry in entries:
            connection.execute(
                "INSERT OR REPLACE INTO jmed_terms "
                "(term_id, zh, ja, reading, category, freq, zh_flag) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    entry.term_id,
                    entry.zh,
                    entry.ja,
                    entry.reading,
                    entry.category,
                    entry.freq,
                    entry.zh_flag,
                ),
            )
            count += 1
        connection.commit()
        return count
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import JMED-DICT mini files.")
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="JSONL output path")
    parser.add_argument("--sqlite", type=Path, help="SQLite output path")
    args = parser.parse_args(argv)

    files = [p for p in args.input_dir.iterdir() if p.is_file()]
    if not files:
        print(f"no input files under {args.input_dir}", file=sys.stderr)
        return 2
    entries = list(iter_entries(files))
    print(f"parsed {len(entries)} term entries")
    if args.output:
        count = write_jsonl(iter(entries), args.output)
        print(f"wrote {count} entries to {args.output}")
    if args.sqlite:
        count = import_to_sqlite(iter(entries), args.sqlite)
        print(f"imported {count} entries into {args.sqlite}")
    if not args.output and not args.sqlite:
        parser.error("provide --output and/or --sqlite")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
