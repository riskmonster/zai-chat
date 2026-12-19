"""Unit tests for markdown-to-docx rendering."""

import io
from typing import Any

from docx import Document

from app.domains.files.rendering import render_markdown_docx


def _reopen(data: bytes) -> Any:
    return Document(io.BytesIO(data))


def test_render_produces_valid_docx() -> None:
    data = render_markdown_docx("# 标题\n\n正文段落\n\n- 要点一\n- 要点二")
    document: Any = _reopen(data)
    texts = [p.text for p in document.paragraphs]
    assert any("标题" in text for text in texts)
    assert any("正文段落" in text for text in texts)
    assert any("要点一" in text for text in texts)


def test_render_table_and_inline_markup() -> None:
    markdown = (
        "| 术语 | 译法 |\n"
        "| --- | --- |\n"
        "| **dosage** | 剂量 |\n"
        "\n"
        "参考 [链接](https://example.com) 与 `code`。"
    )
    document: Any = _reopen(render_markdown_docx(markdown))
    assert len(document.tables) == 1
    assert document.tables[0].rows[1].cells[0].text == "dosage"
    paragraph_texts = [p.text for p in document.paragraphs]
    assert any("链接" in text and "https://" not in text for text in paragraph_texts)
    assert any("code" in text for text in paragraph_texts)
