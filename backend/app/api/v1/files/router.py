"""File endpoints: persistent attachments and markdown export."""

import re
from typing import Annotated, Literal, cast
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, File, Request, Response, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.request_context import get_request_id
from app.db.models.file import File as FileRecord
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.files import storage as file_storage
from app.domains.files import store as file_store
from app.domains.files.parsing import content_type_for, upload_size_limit
from app.domains.files.rendering import render_markdown_docx
from app.domains.files.schemas import (
    FileExportRequest,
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
