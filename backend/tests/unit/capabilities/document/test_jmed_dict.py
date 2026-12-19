"""JMED-DICT importer: header-tolerant CSV/TSV parsing and export."""

import sqlite3
from pathlib import Path

from app.capabilities.document.glossary.jmed_dict import (
    import_to_sqlite,
    iter_entries,
    write_jsonl,
)

_HEADER = "ID,出現形,出現形よみ,出現形ZH,出現形EN\n"


def _write_csv(directory: Path, name: str, body: str) -> Path:
    path = directory / name
    path.write_text(body, encoding="utf-8")
    return path


def test_iter_entries_parses_jmed_columns(tmp_path: Path) -> None:
    _write_csv(
        tmp_path,
        "byomei_sample.csv",
        _HEADER
        + "D001,糖尿病,とうにょうびょう,糖尿病,diabetes mellitus\n"
        + "D002,高血圧,こうけつあつ,高血压,hypertension\n",
    )
    entries = list(iter_entries([tmp_path / "byomei_sample.csv"]))
    assert len(entries) == 2
    first = entries[0]
    assert first.term_id == "D001"
    assert first.ja == "糖尿病"
    assert first.zh == "糖尿病"
    assert first.reading == "とうにょうびょう"
    assert first.category == "disease"


def test_iter_entries_skips_rows_missing_zh_or_ja(tmp_path: Path) -> None:
    _write_csv(
        tmp_path,
        "drug_sample.csv",
        _HEADER + "M001,アスピリン,あすぴりん,阿司匹林,aspirin\nM002,,よみだけ,,orphan\n",
    )
    entries = list(iter_entries([tmp_path / "drug_sample.csv"]))
    assert [entry.term_id for entry in entries] == ["M001"]
    assert entries[0].category == "drug"


def test_iter_entries_tolerates_english_headers_and_tsv(tmp_path: Path) -> None:
    path = tmp_path / "test_terms.tsv"
    path.write_text(
        "id\tja\tyomi\tzh\nT1\t心筋梗塞\tしんきんこうそく\t心肌梗塞\n",
        encoding="utf-8",
    )
    entries = list(iter_entries([path]))
    assert len(entries) == 1
    assert entries[0].ja == "心筋梗塞"
    assert entries[0].zh == "心肌梗塞"
    assert entries[0].category == "test"


def test_write_jsonl_and_sqlite_roundtrip(tmp_path: Path) -> None:
    _write_csv(tmp_path, "ken_sample.csv", _HEADER + "K1,血算,けっさん,血常规,cbc\n")
    entries = list(iter_entries(tmp_path.iterdir()))
    jsonl = tmp_path / "terms.jsonl"
    assert write_jsonl(entries, jsonl) == 1
    db = tmp_path / "terms.db"
    assert import_to_sqlite(entries, db) == 1
    connection = sqlite3.connect(db)
    try:
        row = connection.execute(
            "SELECT zh, ja, reading, category FROM jmed_terms WHERE term_id='K1'"
        ).fetchone()
    finally:
        connection.close()
    assert row == ("血常规", "血算", "けっさん", "test")
