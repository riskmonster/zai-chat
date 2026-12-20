"""File endpoints: persistent attachments, in-memory parsing, markdown export."""

import asyncio
import re
from typing import Annotated, Literal, cast
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, File, Request, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep
from app.capabilities.document.page_llm import transcribe_document_image
from app.capabilities.llm import LlmError, platform_default_credential
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.request_context import get_request_id
from app.db.models.file import File as FileRecord
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.files import storage as file_storage
from app.domains.files import store as file_store
from app.domains.files.parsing import (
    content_type_for,
    image_media_type,
    is_image_filename,
    parse_document,
    upload_size_limit,
    validate_file_upload,
)
from app.domains.files.rendering import render_markdown_docx
from app.domains.files.schemas import (
    FileExportRequest,
    ParsedFileOut,
    UploadedFileOut,
)
from app.repositories.files import get_file_for_user
from app.schemas.common import ApiEnvelope

router = APIRouter(tags=["Files"])

_SAFE_FILENAME = re.compile(r"[^\w\-.\u4e00-\u9fff]+")


def _safe_filename(name: str, fallback: str) -> str:
    cleaned = _SAFE_FILENAME.sub("_", name).strip("._ ")
    return cleaned or fallback


def _attachment_disposition(filename: str) -> str:
    return f"attachment; filename*=UTF-8''{quote(filename)}"


async def _transcribe_image(filename: str, data: bytes) -> str:
    credential = platform_default_credential()
    if credential is None:
        raise ApiError(
            400,
            "MODEL_NOT_CONFIGURED",
            "平台模型暂不可用，无法识别图片文字",
        )
    settings = get_settings()
    try:
        return await transcribe_document_image(
            data,
            image_media_type(filename),
            credential,
            max_tokens=settings.translation_page_max_tokens,
            timeout_seconds=settings.file_parse_llm_timeout_seconds,
        )
    except LlmError as error:
        raise ApiError(
            502, "FILE_IMAGE_TRANSCRIBE_FAILED", "图片文字识别失败，请重试"
        ) from error


def _uploaded_file_out(file: FileRecord) -> UploadedFileOut:
    return UploadedFileOut(
        id=str(file.id),
        file_name=file.filename,
        mime_type=file.mime_type,
        size_bytes=file.size_bytes,
        kind=cast(
            "Literal['pdf', 'image', 'document', 'artifact']", file.kind
        ),
        page_count=file.page_count,
    )


async def _get_owned_file(
    session: AsyncSession, *, user_id: UUID, file_id: UUID
) -> FileRecord:
    file = await get_file_for_user(session, file_id=file_id, user_id=user_id)
    if file is None:
        raise ApiError(404, "NOT_FOUND", "文件不存在")
    return file


@router.post(
    "/files/upload",
    status_code=201,
    response_model=ApiEnvelope[UploadedFileOut],
    operation_id="uploadFile",
)
async def upload_file_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    file: Annotated[UploadFile, File()],
) -> ApiEnvelope[UploadedFileOut]:
    filename = file.filename or "document"
    data = await file.read(upload_size_limit(filename) + 1)
    record = await file_store.create_file_record(
        session,
        user_id=current_user.id,
        filename=filename,
        data=data,
    )
    return ApiEnvelope(
        data=_uploaded_file_out(record),
        request_id=get_request_id(request),
    )


@router.get(
    "/files/{file_id}/download",
    operation_id="downloadFile",
)
async def download_file_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    file_id: UUID,
) -> FileResponse:
    record = await _get_owned_file(
        session, user_id=current_user.id, file_id=file_id
    )
    try:
        target = file_storage.resolve_path(record.storage_path)
    except ValueError as error:
        raise ApiError(404, "NOT_FOUND", "文件不存在") from error
    if not target.is_file():
        raise ApiError(404, "NOT_FOUND", "文件不存在")
    return FileResponse(
        path=target,
        media_type=record.mime_type,
        filename=record.filename,
    )


@router.post(
    "/files/parse",
    response_model=ApiEnvelope[ParsedFileOut],
    operation_id="parseUploadedFile",
)
async def parse_file_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    file: Annotated[UploadFile, File()],
) -> ApiEnvelope[ParsedFileOut]:
    _ = current_user
    settings = get_settings()
    filename = file.filename or "document"
    data = await file.read(upload_size_limit(filename) + 1)
    safe_name = validate_file_upload(filename=filename, data=data)
    extraction: Literal["text", "ocr", "vision"]
    if is_image_filename(safe_name):
        text = await _transcribe_image(safe_name, data)
        extraction = "vision"
    else:
        # OCR fallback on scanned PDFs is CPU-bound and can take tens of
        # seconds; keep it off the event loop.
        parsed = await asyncio.to_thread(
            parse_document, filename=safe_name, data=data
        )
        text = parsed.text
        extraction = parsed.extraction
    if not text.strip():
        raise ApiError(422, "FILE_TEXT_EMPTY", "未能从文件中提取到文本内容")
    if len(text) > settings.file_parse_max_chars:
        raise ApiError(
            413,
            "FILE_TEXT_TOO_LARGE",
            f"文档文本超过 {settings.file_parse_max_chars} 字，请拆分后重试",
        )
    return ApiEnvelope(
        data=ParsedFileOut(
            file_name=_safe_filename(safe_name, "document"),
            char_count=len(text),
            text=text,
            extraction=extraction,
        ),
        request_id=get_request_id(request),
    )


@router.post(
    "/files/exports",
    operation_id="exportDocumentFile",
    response_class=Response,
)
async def export_file_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    payload: FileExportRequest,
) -> Response:
    _ = current_user
    settings = get_settings()
    if len(payload.content) > settings.file_export_max_chars:
        raise ApiError(413, "EXPORT_TOO_LARGE", "导出内容过大，请分段导出")
    stem = _safe_filename(payload.title, "document")
    if payload.format == "markdown":
        body = payload.content.encode("utf-8")
        media_type = "text/markdown; charset=utf-8"
        filename = f"{stem}.md"
    else:
        body = render_markdown_docx(payload.content)
        media_type = content_type_for("export.docx")
        filename = f"{stem}.docx"
    return StreamingResponse(
        iter([body]),
        media_type=media_type,
        headers={
            "Content-Disposition": _attachment_disposition(filename),
            "Content-Length": str(len(body)),
            "X-Request-Id": get_request_id(request),
        },
    )
