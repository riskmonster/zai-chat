"""File-to-markdown parsers dispatched by suffix.

Format handling is delegated to dedicated libraries (``pymupdf4llm``
for PDF, ``markdownify`` for HTML); this module only routes by suffix,
budgets the output and denoises parser artifacts. Heavy dependencies are
imported lazily so the MCP module stays cheap to import. Results are
cached by the caller keyed on file stat + budget.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TypedDict

PDF_SUFFIXES = frozenset({".pdf"})
HTML_SUFFIXES = frozenset({".html", ".htm"})
TEXT_SUFFIXES = frozenset({".md", ".markdown", ".txt", ".json", ".tsv", ".yaml", ".yml"})

SUPPORTED_SUFFIXES = PDF_SUFFIXES | HTML_SUFFIXES | TEXT_SUFFIXES

TRUNCATION_MARKER = "\n\n…（内容已截断）"

_IMAGE_EMBED_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_BR_TAG_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_BLANK_RUN_RE = re.compile(r"\n{3,}")
_TRAILING_SPACE_RE = re.compile(r"[ \t]+\n")


class UnsupportedFormatError(ValueError):
    """Raised when a corpus file suffix has no parser."""


class _PdfMeta(TypedDict):
    total_pages: int
    parsed_pages: int
    page_from: int
    page_to: int


def _truncate(text: str, max_chars: int) -> str:
    if max_chars > 0 and len(text) > max_chars:
        return text[:max_chars] + TRUNCATION_MARKER
    return text


def denoise_markdown(markdown: str) -> str:
    """Strip non-text noise from parser-produced markdown.

    Keeps narrative text, tables, lists, code and link annotations;
    removes image embeds, raw ``<img>`` tags, ``<br>`` line-break
    artifacts (PDF extractors emit them mid-word) and HTML comments,
    then collapses blank-line runs.
    """
    text = _IMAGE_EMBED_RE.sub("", markdown)
    text = _IMG_TAG_RE.sub("", text)
    text = _HTML_COMMENT_RE.sub("", text)
    text = _BR_TAG_RE.sub("", text)
    text = _TRAILING_SPACE_RE.sub("\n", text)
    text = _BLANK_RUN_RE.sub("\n\n", text)
    return text.strip()


def _pdf_to_markdown(
    path: Path, *, max_chars: int, max_pages: int, start_page: int = 1
) -> tuple[str, _PdfMeta]:
    from typing import Any

    import pymupdf
    import pymupdf4llm

    doc: Any = pymupdf.open(path)
    try:
        total_pages = int(doc.page_count)
        first = max(1, start_page)
        last = min(total_pages, first + max(0, max_pages) - 1)
        pages = list(range(first - 1, last)) if first <= last else []
        raw = ""
        if pages:
            p4l: Any = pymupdf4llm
            markdown_raw: Any = p4l.to_markdown(
                doc,
                pages=pages,
                show_progress=False,
                use_ocr=False,
            )
            raw = markdown_raw if isinstance(markdown_raw, str) else ""
    finally:
        doc.close()
    meta = _PdfMeta(
        total_pages=total_pages,
        parsed_pages=len(pages),
        page_from=first,
        page_to=last if pages else first - 1,
    )
    markdown = denoise_markdown(raw)
    note = ""
    if not pages and total_pages > 0:
        note = f"\n\n（PDF 共 {total_pages} 页，start_page={first} 超出页码范围）"
    elif first > 1:
        note = f"\n\n（PDF 共 {total_pages} 页，本次解析第 {first}–{meta['page_to']} 页）"
    elif total_pages > len(pages):
        note = f"\n\n（PDF 共 {total_pages} 页，仅解析前 {len(pages)} 页）"
    budget = max_chars - len(note)
    markdown = _truncate(markdown, budget) if budget > 0 else ""
    return markdown + note, meta


def _html_to_markdown(path: Path, *, max_chars: int) -> str:
    from markdownify import markdownify

    html = path.read_text(encoding="utf-8", errors="replace")
    # No denoise here: markdownify already normalizes HTML, and its
    # hard-break ``  \n`` output is meaningful markdown.
    return _truncate(markdownify(html), max_chars)


def _text_to_markdown(path: Path, *, max_chars: int) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    return _truncate(text, max_chars)


def document_to_markdown(
    path: Path,
    *,
    max_chars: int = 8000,
    max_pages: int = 12,
    start_page: int = 1,
) -> tuple[str, dict[str, object]]:
    """Parse one corpus file into markdown.

    Returns ``(markdown, meta)`` where ``meta`` carries parser diagnostics
    (suffix, total_pages, parsed_pages, truncated). Raises
    :class:`UnsupportedFormatError` for suffixes without a parser.
    """
    suffix = path.suffix.lower()
    meta: dict[str, object] = {"suffix": suffix, "truncated": False}
    if suffix in PDF_SUFFIXES:
        markdown, pdf_meta = _pdf_to_markdown(
            path, max_chars=max_chars, max_pages=max_pages, start_page=start_page
        )
        meta.update(pdf_meta)
        meta["truncated"] = (
            pdf_meta["page_to"] < pdf_meta["total_pages"]
            or len(markdown) >= max_chars
        )
        return markdown, meta
    if suffix in HTML_SUFFIXES:
        markdown = _html_to_markdown(path, max_chars=max_chars)
        meta["truncated"] = path.stat().st_size > 0 and len(markdown) >= max_chars
        return markdown, meta
    if suffix in TEXT_SUFFIXES:
        markdown = _text_to_markdown(path, max_chars=max_chars)
        meta["truncated"] = len(markdown) >= max_chars
        return markdown, meta
    raise UnsupportedFormatError(
        f"{path.name}: unsupported suffix {suffix!r} "
        f"(supported: {', '.join(sorted(SUPPORTED_SUFFIXES))})"
    )
