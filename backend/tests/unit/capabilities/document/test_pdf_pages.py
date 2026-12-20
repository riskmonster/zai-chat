"""PDF page primitives: text-layer detection, block extraction, page rendering."""

from typing import Any, cast

import pymupdf
import pytest

from app.capabilities.document.pdf_pages import (
    extract_text_blocks,
    has_text_layer,
    open_pdf,
    page_count,
    render_page_png,
)


def _text_pdf() -> bytes:
    document = cast(Any, pymupdf.open())
    page = document.new_page()
    page.insert_text((72, 72), "糖尿病の診断基準と治療方針", fontsize=14, fontname="japan")
    page.insert_text(
        (72, 120), "空腹時血糖 126 mg/dL 以上", fontsize=11, fontname="japan"
    )
    data = document.tobytes()
    document.close()
    return cast(bytes, data)


def _scan_pdf() -> bytes:
    document = cast(Any, pymupdf.open())
    page = document.new_page()
    pixmap = page.get_pixmap(dpi=72)
    page.insert_image(page.rect, pixmap=pixmap)
    data = document.tobytes()
    document.close()
    return cast(bytes, data)


def test_open_pdf_page_count_and_text_layer() -> None:
    document = open_pdf(_text_pdf())
    assert page_count(document) == 1
    assert has_text_layer(document) is True
    document.close()


def test_scanned_pdf_has_no_text_layer() -> None:
    document = open_pdf(_scan_pdf())
    assert has_text_layer(document) is False
    document.close()


def test_extract_text_blocks_returns_reading_order_text() -> None:
    document = open_pdf(_text_pdf())
    blocks = extract_text_blocks(document, 0)
    texts = [block.text for block in blocks if block.kind == "text"]
    assert any("糖尿病" in text for text in texts)
    assert all(block.bbox[2] > block.bbox[0] for block in blocks)
    document.close()


def test_render_page_png_produces_png_bytes() -> None:
    document = open_pdf(_text_pdf())
    png = render_page_png(document, 0, dpi=100)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    document.close()


def test_open_pdf_rejects_non_pdf() -> None:
    with pytest.raises(pymupdf.FileDataError):
        open_pdf(b"not a pdf")


def test_image_to_pdf_bytes_wraps_single_page() -> None:
    from app.capabilities.document.pdf_pages import image_to_pdf_bytes

    document = cast(Any, pymupdf.open())
    page = document.new_page(width=200, height=100)
    pixmap = page.get_pixmap(dpi=96)
    png = pixmap.tobytes("png")
    document.close()

    pdf_bytes = image_to_pdf_bytes(cast(bytes, png))
    assert pdf_bytes.startswith(b"%PDF")

    wrapped = open_pdf(pdf_bytes)
    assert page_count(wrapped) == 1
    rendered = render_page_png(wrapped, 0, dpi=72)
    assert rendered[:8] == b"\x89PNG\r\n\x1a\n"
    wrapped.close()
