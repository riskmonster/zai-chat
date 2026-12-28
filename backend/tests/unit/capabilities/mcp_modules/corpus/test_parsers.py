"""Tests for corpus file-to-markdown parsers."""

from pathlib import Path

import pytest

from app.capabilities.mcp_modules.corpus.parsers import (
    TRUNCATION_MARKER,
    UnsupportedFormatError,
    denoise_markdown,
    document_to_markdown,
)


def test_text_file_passthrough(tmp_path: Path) -> None:
    target = tmp_path / "note.md"
    target.write_text("# 标题\n正文内容", encoding="utf-8")
    markdown, meta = document_to_markdown(target, max_chars=8000, max_pages=12)
    assert "正文内容" in markdown
    assert meta["suffix"] == ".md"


def test_text_file_truncates(tmp_path: Path) -> None:
    target = tmp_path / "long.txt"
    target.write_text("x" * 500, encoding="utf-8")
    markdown, _ = document_to_markdown(target, max_chars=100, max_pages=12)
    assert TRUNCATION_MARKER in markdown
    assert len(markdown) < 200


def test_html_to_markdown(tmp_path: Path) -> None:
    target = tmp_path / "page.html"
    target.write_text(
        "<html><body><h1>指南</h1><p>推荐<strong>甲类</strong>药物</p></body></html>",
        encoding="utf-8",
    )
    markdown, meta = document_to_markdown(target, max_chars=8000, max_pages=12)
    assert "指南" in markdown
    assert "甲类" in markdown
    assert meta["suffix"] == ".html"


def test_unsupported_suffix_raises(tmp_path: Path) -> None:
    target = tmp_path / "data.bin"
    target.write_bytes(b"\x00\x01")
    with pytest.raises(UnsupportedFormatError):
        document_to_markdown(target, max_chars=100, max_pages=1)


def _make_pdf(path: Path, pages_text: list[str]) -> None:
    from typing import Any

    import pymupdf

    doc: Any = pymupdf.open()
    for text in pages_text:
        page: Any = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()


def test_pdf_to_markdown_respects_page_cap(tmp_path: Path) -> None:
    target = tmp_path / "doc.pdf"
    _make_pdf(target, ["page one alpha", "page two beta", "page three gamma"])
    markdown, meta = document_to_markdown(
        target, max_chars=8000, max_pages=2
    )
    assert meta["total_pages"] == 3
    assert meta["parsed_pages"] == 2
    assert "page one alpha" in markdown
    assert "page three gamma" not in markdown
    assert "仅解析前 2 页" in markdown


def test_pdf_start_page_reads_middle_range(tmp_path: Path) -> None:
    target = tmp_path / "doc3.pdf"
    _make_pdf(target, ["page one alpha", "page two beta", "page three gamma"])
    markdown, meta = document_to_markdown(
        target, max_chars=8000, max_pages=1, start_page=2
    )
    assert meta["page_from"] == 2
    assert meta["page_to"] == 2
    assert "page two beta" in markdown
    assert "page one alpha" not in markdown
    assert "page three gamma" not in markdown
    assert "本次解析第 2–2 页" in markdown


def test_pdf_start_page_beyond_end_returns_empty(tmp_path: Path) -> None:
    target = tmp_path / "doc4.pdf"
    _make_pdf(target, ["only page"])
    markdown, meta = document_to_markdown(
        target, max_chars=8000, max_pages=5, start_page=99
    )
    assert meta["parsed_pages"] == 0
    assert meta["page_from"] == 99
    assert meta["page_to"] == 98
    assert "only page" not in markdown


def test_pdf_truncation_marker_when_pages_capped(tmp_path: Path) -> None:
    target = tmp_path / "doc2.pdf"
    _make_pdf(target, ["only page"])
    markdown, meta = document_to_markdown(
        target, max_chars=5, max_pages=1
    )
    assert meta["truncated"] is True
    assert len(markdown) <= 5 + len(TRUNCATION_MARKER) + 60


def test_denoise_markdown_strips_non_text_noise() -> None:
    raw = (
        "# 标题\n\n"
        "正文あるい<br>は続き。\n\n"
        "![figure](img.png)\n\n"
        '<img src="x.png" alt="fig">\n\n'
        "<!-- page 3 -->\n\n"
        "[参考链接](https://example.com) 保留。\n\n\n\n"
        "表格 | 列<br>内换行 |\n"
    )
    cleaned = denoise_markdown(raw)
    assert "あるいは続き" in cleaned
    assert "figure" not in cleaned
    assert "img.png" not in cleaned
    assert "page 3" not in cleaned
    assert "参考链接" in cleaned and "https://example.com" in cleaned
    assert "<br" not in cleaned
    assert "\n\n\n" not in cleaned
