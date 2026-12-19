"""File endpoints: in-memory document parsing and markdown file export."""

import re
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Request, Response, UploadFile
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.files.parsing import content_type_for, extract_text
from app.domains.files.rendering import render_markdown_docx
from app.domains.files.schemas import FileExportRequest, ParsedFileOut
from app.schemas.common import ApiEnvelope

router = APIRouter(tags=["Files"])

_SAFE_FILENAME = re.compile(r"[^\w\-.\u4e00-\u9fff]+")


def _safe_filename(name: str, fallback: str) -> str:
    cleaned = _SAFE_FILENAME.sub("_", name).strip("._ ")
    return cleaned or fallback


def _attachment_disposition(filename: str) -> str:
    return f"attachment; filename*=UTF-8''{quote(filename)}"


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
    data = await file.read(settings.file_parse_max_bytes + 1)
    text = extract_text(filename=file.filename or "document", data=data)
    return ApiEnvelope(
        data=ParsedFileOut(
            file_name=_safe_filename(file.filename or "document", "document"),
            char_count=len(text),
            text=text,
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
