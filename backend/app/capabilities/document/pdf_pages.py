"""PDF page-level primitives built on PyMuPDF.

Two extraction modes share one entry point:

- text-layer PDFs: :func:`extract_text_blocks` returns reading-order blocks
  (headings, paragraphs, table-ish lines) for the translation pipeline;
- scanned PDFs: :func:`render_page_png` produces the page image consumed by
  the vision-model transcription stage.

Functions are synchronous and CPU-bound; callers on the async path should
offload via ``asyncio.to_thread`` or run them inside worker jobs.

PyMuPDF's page/document methods are backed by an untyped C extension, so the
public functions accept the narrow protocols below instead of the raw
``pymupdf`` types; :func:`open_pdf` is the only place that touches them.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

import pymupdf

TEXT_BLOCK_KIND = 0
_PROBE_PAGE_LIMIT = 10

# ``page.get_text("blocks")`` row shape; the text slot is ``None`` for image blocks.
BlockRow = tuple[float, float, float, float, str | None, int, int]


class PdfPage(Protocol):
    def get_text(self, option: str, **kwargs: object) -> object: ...

    def get_pixmap(self, **kwargs: object) -> "PdfPixmap": ...


class PdfPixmap(Protocol):
    def tobytes(self, output: str) -> bytes: ...


class PdfDocument(Protocol):
    @property
    def page_count(self) -> int: ...

    def __getitem__(self, index: int) -> PdfPage: ...

    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class PdfTextBlock:
    kind: str  # "text" | "image"
    text: str
    bbox: tuple[float, float, float, float]


def open_pdf(source: bytes | str | Path) -> PdfDocument:
    """Open PDF bytes or a filesystem path; raises on invalid input."""
    if isinstance(source, bytes):
        return cast(PdfDocument, pymupdf.open(stream=source, filetype="pdf"))
    return cast(PdfDocument, pymupdf.open(str(source)))


def page_count(document: PdfDocument) -> int:
    return document.page_count


def _page(document: PdfDocument, page_index: int) -> PdfPage:
    return document[page_index]


def has_text_layer(document: PdfDocument) -> bool:
    """Sample the first pages; a scanned PDF yields no extractable text."""
    limit = min(page_count(document), _PROBE_PAGE_LIMIT)
    for index in range(limit):
        text = cast(str, _page(document, index).get_text("text")).strip()
        if len(text) >= 20:
            return True
    return False


def render_page_png(document: PdfDocument, page_index: int, *, dpi: int = 200) -> bytes:
    """Rasterize one page (0-based) to PNG bytes for vision-model input."""
    pixmap = _page(document, page_index).get_pixmap(dpi=dpi)
    return pixmap.tobytes("png")


def extract_text_blocks(document: PdfDocument, page_index: int) -> list[PdfTextBlock]:
    """Return reading-order text/image blocks for one page (0-based)."""
    raw_blocks = cast(
        "list[BlockRow]", _page(document, page_index).get_text("blocks", sort=True)
    )
    result: list[PdfTextBlock] = []
    for x0, y0, x1, y1, text, _block_no, block_type in raw_blocks:
        kind = "text" if block_type == TEXT_BLOCK_KIND else "image"
        content = text.strip() if kind == "text" and isinstance(text, str) else ""
        if kind == "text" and not content:
            continue
        result.append(
            PdfTextBlock(
                kind=kind,
                text=content,
                bbox=(x0, y0, x1, y1),
            )
        )
    return result


class PdfPixmapSize(Protocol):
    width: int
    height: int


class PdfImagePage(Protocol):
    def insert_image(self, rect: object, *, stream: bytes) -> object: ...


class PdfWriterDocument(Protocol):
    def new_page(self, *, width: float, height: float) -> PdfImagePage: ...

    def tobytes(self, **kwargs: object) -> bytes: ...

    def close(self) -> None: ...


def image_to_pdf_bytes(image_data: bytes) -> bytes:
    """Wrap a single raster image into a one-page PDF document.

    Point dimensions assume 96dpi so the page aspect matches the pixels;
    the vision transcription stage only needs a faithful page render.
    """
    pixmap = cast(PdfPixmapSize, pymupdf.Pixmap(image_data))
    width = float(pixmap.width) * 72.0 / 96.0
    height = float(pixmap.height) * 72.0 / 96.0
    document = cast(PdfWriterDocument, pymupdf.open())
    try:
        page = document.new_page(width=width, height=height)
        rect = cast("object", pymupdf.Rect(0, 0, width, height))
        page.insert_image(rect, stream=image_data)
        return document.tobytes(garbage=4, deflate=True)
    finally:
        document.close()
