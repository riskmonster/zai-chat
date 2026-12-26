"""Render markdown to docx: lightweight heading/paragraph/list/table conversion."""

import io
import re
from typing import Any

_TABLE_ROW = re.compile(r"^\s*\|(.+)\|\s*$")
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_LIST_ITEM = re.compile(r"^\s*[-*+]\s+(.*)$")
_ORDERED_ITEM = re.compile(r"^\s*\d+[.)]\s+(.*)$")


def render_markdown_docx(markdown: str) -> bytes:
    """把 markdown 文本渲染为 docx 字节流。"""
    try:
        from docx import Document
    except ImportError as error:  # pragma: no cover - 依赖缺失属部署问题
        raise RuntimeError("python-docx unavailable") from error

    document: Any = Document()
    lines = markdown.replace("\r\n", "\n").split("\n")
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue
        table_rows = _collect_table(lines, index)
        if table_rows is not None:
            _render_table(document, table_rows[0])
            index = table_rows[1]
            continue
        heading = _HEADING.match(stripped)
        if heading is not None:
            level = min(len(heading.group(1)), 4)
            document.add_heading(heading.group(2).strip(), level=level)
            index += 1
            continue
        list_item = _LIST_ITEM.match(line) or _ORDERED_ITEM.match(line)
        if list_item is not None:
            document.add_paragraph(list_item.group(1).strip(), style="List Bullet")
            index += 1
            continue
        document.add_paragraph(_strip_inline(stripped))
        index += 1
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _collect_table(lines: list[str], start: int) -> tuple[list[list[str]], int] | None:
    """Return (data rows as cell lists, next line index) when a table starts here."""
    if _TABLE_ROW.match(lines[start]) is None:
        return None
    rows: list[list[str]] = []
    index = start
    while index < len(lines):
        match = _TABLE_ROW.match(lines[index])
        if match is None:
            break
        inner = match.group(1)
        index += 1
        # skip separator rows like |---|---|
        if set(inner) <= set("|-: "):
            continue
        rows.append([cell.strip() for cell in inner.split("|")])
    if len(rows) < 2:
        return None
    return rows, index


def _render_table(document: Any, rows: list[list[str]]) -> None:
    table: Any = document.add_table(rows=len(rows), cols=max(len(row) for row in rows))
    table.style = "Table Grid"
    for row_index, row in enumerate(rows):
        for col_index, cell_text in enumerate(row):
            if col_index < len(table.rows[row_index].cells):
                table.rows[row_index].cells[col_index].text = _strip_inline(cell_text)


def _strip_inline(text: str) -> str:
    """Strip inline markdown markers (bold/italic/code/links), keep readable text."""
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(\*\*|__)(.*?)\1", r"\2", text)
    text = re.sub(r"(\*|_)(.*?)\1", r"\2", text)
    return text
