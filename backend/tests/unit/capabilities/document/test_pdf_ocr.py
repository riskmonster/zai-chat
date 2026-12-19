"""OCR reading-order helpers: line clustering and fragment joining."""

from app.capabilities.document.pdf_ocr import OcrLine, order_ocr_lines


def _fragment(
    text: str, x0: float, y0: float, x1: float, y1: float, score: float = 0.9
) -> OcrLine:
    return OcrLine(text=text, score=score, x0=x0, y0=y0, x1=x1, y1=y1)


def test_order_ocr_lines_empty() -> None:
    assert order_ocr_lines([]) == []


def test_order_ocr_lines_top_to_bottom_left_to_right() -> None:
    items = [
        _fragment("第二行", 50, 200, 300, 240),
        _fragment("第一行右", 450, 100, 600, 140),
        _fragment("第一行左", 50, 100, 380, 140),
    ]
    assert order_ocr_lines(items) == ["第一行左 第一行右", "第二行"]


def test_order_ocr_lines_joins_cjk_fragments_without_space() -> None:
    # 相邻碎片 (间距小于字高) 直接拼接, 不插空格
    items = [
        _fragment("免疫", 50, 100, 140, 140),
        _fragment("应答", 145, 100, 235, 140),
    ]
    assert order_ocr_lines(items) == ["免疫应答"]


def test_order_ocr_lines_separates_distant_fragments() -> None:
    # 同一视觉行上相距较远的碎片 (如页码) 用空格分隔
    items = [
        _fragment("正文", 50, 100, 200, 140),
        _fragment("25", 700, 100, 740, 140),
    ]
    assert order_ocr_lines(items) == ["正文 25"]


def test_order_ocr_lines_skips_blank_text() -> None:
    items = [
        _fragment("  ", 50, 100, 200, 140),
        _fragment("有效文本", 50, 200, 300, 240),
    ]
    assert order_ocr_lines(items) == ["有效文本"]
