"""Document parsing: extract plain text from txt/md/docx/pdf in memory.

Image uploads (jpg/jpeg/png/webp) are validated here but transcribed
asynchronously by the router via the platform vision model — this module
stays synchronous and IO-free.
"""

import io
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.errors import ApiError

ALLOWED_EXTENSIONS = frozenset(
    {".txt", ".md", ".markdown", ".docx", ".pdf", ".jpg", ".jpeg", ".png", ".webp"}
)

IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})

_IMAGE_MEDIA_TYPE = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

_EXTENSION_BY_NAME = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

_TEXT_EXTENSIONS = frozenset({".txt", ".md", ".markdown"})


def is_image_filename(filename: str) -> bool:
    return Path(filename).suffix.lower() in IMAGE_EXTENSIONS


def image_media_type(filename: str) -> str:
    return _IMAGE_MEDIA_TYPE.get(Path(filename).suffix.lower(), "image/jpeg")


def validate_file_upload(*, filename: str, data: bytes) -> str:
    """Validate the upload and return the sanitized filename."""
    settings = get_settings()
    if len(data) == 0:
        raise ApiError(400, "FILE_EMPTY", "文件内容为空")
    safe_name = Path(filename).name or "document"
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ApiError(
            400,
            "FILE_FORMAT_UNSUPPORTED",
            "不支持的文件格式，仅支持 txt/md/docx/pdf/jpg/png/webp",
        )
    limit = (
        settings.file_parse_max_bytes
        if suffix in IMAGE_EXTENSIONS
        else settings.file_parse_document_max_bytes
    )
    if len(data) > limit:
        raise ApiError(
            413,
            "FILE_TOO_LARGE",
            f"文件过大（上限 {limit // 1024 // 1024}MB），请拆分后重试",
        )
    return safe_name


def extract_text(*, filename: str, data: bytes) -> str:
    """Extract plain text by extension; reject oversized text instead of truncating."""
    settings = get_settings()
    safe_name = validate_file_upload(filename=filename, data=data)
    suffix = Path(safe_name).suffix.lower()
    if suffix in _TEXT_EXTENSIONS:
        text = _decode_text(data)
    elif suffix == ".docx":
        text = _extract_docx(data)
    elif suffix == ".pdf":
        text = _extract_pdf(data)
    else:
        raise ApiError(
            400, "FILE_FORMAT_UNSUPPORTED", "图片文件请通过图片转录通道处理"
        )
    if not text.strip():
        raise ApiError(422, "FILE_TEXT_EMPTY", "未能从文件中提取到文本内容")
    if len(text) > settings.file_parse_max_chars:
        raise ApiError(
            413,
            "FILE_TEXT_TOO_LARGE",
            f"文档文本超过 {settings.file_parse_max_chars} 字，请拆分后重试",
        )
    return text


def content_type_for(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    return _EXTENSION_BY_NAME.get(suffix, "application/octet-stream")


def _decode_text(data: bytes) -> str:
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_docx(data: bytes) -> str:
    try:
        from docx import Document
    except ImportError as error:  # pragma: no cover - 依赖缺失属部署问题
        raise ApiError(500, "FILE_PARSE_UNAVAILABLE", "文档解析组件不可用") from error
    try:
        document: Any = Document(io.BytesIO(data))
    except Exception as error:
        raise ApiError(422, "FILE_PARSE_FAILED", "docx 文件解析失败") from error
    parts: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            line = " | ".join(cell for cell in cells if cell)
            if line:
                parts.append(line)
    return "\n".join(parts)


def _extract_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as error:  # pragma: no cover - 依赖缺失属部署问题
        raise ApiError(500, "FILE_PARSE_UNAVAILABLE", "文档解析组件不可用") from error
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "") for page in reader.pages]
    except Exception as error:
        raise ApiError(422, "FILE_PARSE_FAILED", "pdf 文件解析失败或为扫描件") from error
    return "\n\n".join(page.strip() for page in pages if page.strip())
