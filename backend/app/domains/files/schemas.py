from typing import Literal

from pydantic import Field

from app.schemas.common import CamelModel


class ParsedFileOut(CamelModel):
    file_name: str
    char_count: int
    text: str
    extraction: Literal["text", "ocr", "vision"]


class FileExportRequest(CamelModel):
    title: str = Field(min_length=1, max_length=200)
    format: Literal["markdown", "docx"] = "docx"
    content: str = Field(min_length=1)


class UploadedFileOut(CamelModel):
    id: str
    file_name: str
    mime_type: str
    size_bytes: int
    kind: Literal["pdf", "image", "document", "artifact"]
    page_count: int | None = None
