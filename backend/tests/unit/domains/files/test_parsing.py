"""Unit tests for file parsing: validation, text/docx/pdf extraction, size limits."""

import io
from typing import Any, cast

import pytest
from docx import Document
from pypdf import PdfWriter

from app.core.errors import ApiError
from app.domains.files.parsing import (
    extract_text,
    image_media_type,
    is_image_filename,
    upload_size_limit,
    validate_file_upload,
)


def test_validate_rejects_empty() -> None:
    with pytest.raises(ApiError) as error:
        validate_file_upload(filename="a.txt", data=b"")
    assert error.value.status_code == 400


def test_validate_rejects_unsupported_extension() -> None:
    with pytest.raises(ApiError) as error:
        validate_file_upload(filename="a.exe", data=b"data")
    assert error.value.code == "FILE_FORMAT_UNSUPPORTED"


def test_validate_sanitizes_path_traversal_name() -> None:
    name = validate_file_upload(filename="../etc/passwd.txt", data=b"hi")
    assert name == "passwd.txt"


def test_extract_utf8_text() -> None:
    text = extract_text(filename="note.txt", data="第一行\n第二行".encode())
    assert text == "第一行\n第二行"


def test_extract_gbk_fallback_text() -> None:
    data = "中文内容".encode("gb18030")
    text = extract_text(filename="note.txt", data=data)
    assert "中文内容" in text


def test_extract_markdown() -> None:
    text = extract_text(filename="doc.md", data="# 标题\n\n正文".encode())
    assert text.startswith("# 标题")


def test_extract_docx() -> None:
    document: Any = Document()
    document.add_heading("研究背景", level=1)
    document.add_paragraph("这是正文段落。")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "指标"
    table.rows[0].cells[1].text = "数值"
    buffer = io.BytesIO()
    document.save(buffer)

    text = extract_text(filename="paper.docx", data=buffer.getvalue())
    assert "研究背景" in text
    assert "这是正文段落" in text
    assert "指标 | 数值" in text


def test_extract_pdf_without_text_layer() -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = io.BytesIO()
    writer.write(buffer)

    with pytest.raises(ApiError) as error:
        extract_text(filename="scan.pdf", data=buffer.getvalue())
    assert error.value.code == "FILE_TEXT_EMPTY"


def test_extract_pdf_rejects_non_pdf_bytes() -> None:
    with pytest.raises(ApiError) as error:
        extract_text(filename="fake.pdf", data=b"this is not a pdf")
    assert error.value.code == "FILE_PARSE_FAILED"


def test_extract_pdf_text_layer_fast_path() -> None:
    import pymupdf

    document = cast(Any, pymupdf.open())
    page = document.new_page()
    page.insert_text((72, 72), "空腹時血糖 126 mg/dL", fontsize=11)
    data = cast(bytes, document.tobytes())
    document.close()

    text = extract_text(filename="paper.pdf", data=data)
    assert "126 mg/dL" in text


def test_upload_size_limit_by_kind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "file_parse_max_bytes", 1024)
    monkeypatch.setattr(settings, "file_parse_document_max_bytes", 4096)

    assert upload_size_limit("photo.jpg") == 1024
    assert upload_size_limit("paper.pdf") == 4096
    assert upload_size_limit("notes.txt") == 4096


def test_validate_accepts_image_extensions() -> None:
    for filename in ("photo.jpg", "photo.jpeg", "scan.png", "img.webp"):
        assert validate_file_upload(filename=filename, data=b"img") == filename


def test_extract_text_rejects_image_suffix() -> None:
    with pytest.raises(ApiError) as error:
        extract_text(filename="photo.png", data=b"img")
    assert error.value.code == "FILE_FORMAT_UNSUPPORTED"


def test_is_image_filename_and_media_type() -> None:
    assert is_image_filename("a/b/PHOTO.JPG") is True
    assert is_image_filename("doc.pdf") is False
    assert image_media_type("x.png") == "image/png"
    assert image_media_type("x.webp") == "image/webp"
    assert image_media_type("x.jpeg") == "image/jpeg"


def test_extract_rejects_oversized_text(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "file_parse_max_chars", 10)
    with pytest.raises(ApiError) as error:
        extract_text(filename="big.txt", data=("x" * 100).encode())
    assert error.value.code == "FILE_TEXT_TOO_LARGE"


def test_validate_document_limit_exceeds_image_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "file_parse_max_bytes", 2 * 1024 * 1024)
    monkeypatch.setattr(settings, "file_parse_document_max_bytes", 8 * 1024 * 1024)

    # 文档走独立的宽松上限
    assert validate_file_upload(filename="paper.pdf", data=b"x" * (4 * 1024 * 1024)) == "paper.pdf"
    # 图片仍受 file_parse_max_bytes 约束
    with pytest.raises(ApiError) as error:
        validate_file_upload(filename="photo.jpg", data=b"x" * (4 * 1024 * 1024))
    assert error.value.code == "FILE_TOO_LARGE"
    assert "上限 2MB" in error.value.message
    # 文档超过自身上限同样拒绝
    with pytest.raises(ApiError) as doc_error:
        validate_file_upload(filename="paper.pdf", data=b"x" * (16 * 1024 * 1024))
    assert doc_error.value.code == "FILE_TOO_LARGE"
