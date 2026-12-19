"""OCR text extraction for scanned PDFs via RapidOCR (ONNX Runtime).

RapidOCR runs the PP-OCR detection/recognition models through ONNX Runtime,
so it works on CPU-only deployments without the PaddlePaddle stack. The
engine is created lazily on first use because model loading costs a couple
of seconds and pulls in heavy native dependencies (onnxruntime, opencv).

OCR output is plain text lines only — no semantic block types. It serves as
a fallback for ``/files/parse`` and as a degraded path for the translation
pipeline, not as a replacement for vision-model transcription.
"""

import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, cast

import numpy as np

from app.capabilities.document.pdf_pages import (
    PdfDocument,
    page_count,
    render_page_png,
)

logger = logging.getLogger(__name__)

_OCR_MIN_SCORE = 0.5

_engine: Any = None
_engine_lock = threading.Lock()


def _get_engine() -> Any:
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                from rapidocr import RapidOCR  # pyright: ignore[reportMissingImports]

                _engine = RapidOCR()
    return _engine


@dataclass(frozen=True, slots=True)
class OcrLine:
    """One recognized text fragment with its page-space bounding box."""

    text: str
    score: float
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> float:
        return max(self.y1 - self.y0, 1.0)


def _collect_items(png: bytes) -> list[OcrLine]:
    result = _get_engine()(png)
    if result is None or result.txts is None:
        return []
    boxes = cast("np.ndarray", result.boxes)
    texts = cast("list[str]", result.txts)
    scores = cast("np.ndarray", result.scores)
    items: list[OcrLine] = []
    for box, text, score in zip(boxes, texts, scores, strict=True):
        value = str(text).strip()
        confidence = float(score)
        if not value or confidence < _OCR_MIN_SCORE:
            continue
        xs = box[:, 0]
        ys = box[:, 1]
        items.append(
            OcrLine(
                text=value,
                score=confidence,
                x0=float(xs.min()),
                y0=float(ys.min()),
                x1=float(xs.max()),
                y1=float(ys.max()),
            )
        )
    return items


def _join_fragments(line: list[OcrLine]) -> str:
    parts: list[str] = []
    previous: OcrLine | None = None
    for item in line:
        if previous is not None:
            gap = item.x0 - previous.x1
            # CJK text flows without spaces; separated fragments get one.
            separator = "" if gap <= previous.height else " "
            parts.append(separator + item.text)
        else:
            parts.append(item.text)
        previous = item
    return "".join(parts)


def order_ocr_lines(items: list[OcrLine]) -> list[str]:
    """Cluster OCR fragments into visual lines, ordered top-to-bottom."""
    if not items:
        return []
    heights = sorted(item.height for item in items)
    median_height = heights[len(heights) // 2]
    tolerance = median_height * 0.6
    items.sort(key=lambda item: item.cy)
    lines: list[list[OcrLine]] = []
    line_cy = 0.0
    for item in items:
        if not lines or abs(item.cy - line_cy) > tolerance:
            lines.append([item])
            line_cy = item.cy
        else:
            lines[-1].append(item)
            line_cy = sum(member.cy for member in lines[-1]) / len(lines[-1])
    texts: list[str] = []
    for line in lines:
        line.sort(key=lambda item: item.x0)
        text = _join_fragments(line).strip()
        if text:
            texts.append(text)
    return texts


def ocr_pdf_text(
    document: PdfDocument,
    *,
    dpi: int,
    max_pages: int,
    max_chars: int,
    time_budget_seconds: float,
) -> str:
    """OCR pages into plain text; '' when nothing found.

    Stops early on whichever bound hits first: ``max_pages``, accumulated
    ``max_chars``, or ``time_budget_seconds`` elapsed — page OCR cost varies
    with document density and host CPU, so page count alone is not a
    reliable latency bound.
    """
    total = min(page_count(document), max_pages)
    deadline = time.monotonic() + time_budget_seconds
    chunks: list[str] = []
    char_count = 0
    for index in range(total):
        if char_count >= max_chars or time.monotonic() >= deadline:
            break
        png = render_page_png(document, index, dpi=dpi)
        try:
            lines = order_ocr_lines(_collect_items(png))
        except Exception:
            logger.warning("OCR failed on page %s", index + 1, exc_info=True)
            continue
        text = "\n".join(lines).strip()
        if text:
            chunks.append(text)
            char_count += len(text)
    return "\n\n".join(chunks)
