"""Corpus file parsing: PDF / HTML / Markdown -> page blocks.

PDF extraction prefers PyMuPDF (already a backend dependency); pypdf is the
fallback when a page yields no text (CID-encoded Japanese PDFs occasionally
need it). HTML uses a stdlib parser — no new dependency. Markdown/text are
read as-is with a synthetic single page.
"""

from __future__ import annotations

import logging
import re
from html.parser import HTMLParser
from pathlib import Path

from app.domains.medrag.chunking import PageBlock

logger = logging.getLogger(__name__)

_MAX_PDF_PAGES = 2000
_MIN_USEFUL_CHARS = 20


def parse_pdf(path: Path) -> list[PageBlock]:
    import pymupdf

    blocks: list[PageBlock] = []
    try:
        doc = pymupdf.open(str(path))
    except Exception:
        return _parse_pdf_pypdf(path)
    try:
        for index in range(min(doc.page_count, _MAX_PDF_PAGES)):
            page = doc.load_page(index)
            text = page.get_text("text") or ""
            blocks.append(PageBlock(page_no=index + 1, text=text))
    finally:
        doc.close()
    if _useful_chars(blocks) < _MIN_USEFUL_CHARS:
        fallback = _parse_pdf_pypdf(path)
        if _useful_chars(fallback) > _useful_chars(blocks):
            return fallback
    return blocks


def _parse_pdf_pypdf(path: Path) -> list[PageBlock]:
    from pypdf import PdfReader

    try:
        reader = PdfReader(str(path))
    except Exception as error:
        logger.warning("pypdf open failed for %s: %s", path, error)
        return []
    blocks: list[PageBlock] = []
    for index, page in enumerate(reader.pages[:_MAX_PDF_PAGES]):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        blocks.append(PageBlock(page_no=index + 1, text=text))
    return blocks


def _useful_chars(blocks: list[PageBlock]) -> int:
    return sum(
        len(re.sub(r"\s", "", block.text))
        for block in blocks
        if block.text.strip()
    )


class _TextExtractor(HTMLParser):
    """Stdlib HTML -> text: keeps block-level breaks, drops script/style."""

    _SKIP_TAGS = frozenset({"script", "style", "noscript", "svg"})
    _BREAK_TAGS = frozenset(
        {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article"}
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP_TAGS:
            self._skip_depth += 1
        elif tag in self._BREAK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag in self._BREAK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def text(self) -> str:
        return "".join(self._parts)


def parse_html(path: Path) -> list[PageBlock]:
    parser = _TextExtractor()
    try:
        parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as error:
        logger.warning("html parse failed for %s: %s", path, error)
        return []
    lines = [line.strip() for line in parser.text().splitlines()]
    text = "\n".join(line for line in lines if line)
    if not text.strip():
        return []
    return [PageBlock(page_no=1, text=text)]


def parse_markdown(path: Path) -> list[PageBlock]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return [PageBlock(page_no=None, text=text)] if text.strip() else []


def parse_file(path: Path) -> list[PageBlock]:
    """Dispatch on suffix; returns page blocks (possibly empty)."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(path)
    if suffix in {".html", ".htm"}:
        return parse_html(path)
    if suffix in {".md", ".txt"}:
        return parse_markdown(path)
    return []
