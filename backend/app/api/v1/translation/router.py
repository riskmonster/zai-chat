"""Translation job endpoints: upload, status, page detail, SSE, artifact."""

import asyncio
import re
import tempfile
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Header, Query, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import JobEventBrokerDep, SessionDep
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.request_context import get_request_id
from app.db.models.translation import TranslationJob
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.translation import service, storage
from app.domains.translation.schemas import (
    TranslationJobDetailOut,
    TranslationJobOut,
    TranslationPageOut,
    TranslationPageStatusOut,
)
from app.schemas.common import ApiEnvelope

router = APIRouter(tags=["Translations"])


@router.post(
    "/translations/upload",
    response_model=ApiEnvelope[TranslationJobOut],
    operation_id="uploadTranslationDocument",
)
async def upload_translation_document_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    file: Annotated[UploadFile, File()],
    doc_type: Annotated[str, Form(alias="docType")] = "other",
    filename: Annotated[str | None, Form()] = None,
) -> ApiEnvelope[TranslationJobOut]:
    """Direct document upload → translation job (PDF or single image)."""
    resolved_name = (filename or file.filename or "").strip() or "document.pdf"
    if not service.is_translation_upload(resolved_name):
        raise ApiError(
            400, "FILE_KIND_UNSUPPORTED", "仅支持 PDF 或图片文件创建翻译任务"
        )
    settings = get_settings()
    suffix = Path(resolved_name).suffix.lower() or ".bin"
    with tempfile.NamedTemporaryFile(
        prefix="translation-upload-", suffix=suffix, delete=False
    ) as tmp:
        staged = Path(tmp.name)
        size = 0
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > settings.translation_upload_max_bytes:
                raise ApiError(
                    413, "TRANSLATION_TOO_LARGE", "文件超过大小上限，请拆分后重试"
                )
            tmp.write(chunk)
    try:
        job = await service.create_translation_job_upload(
            session,
            user_id=current_user.id,
            filename=resolved_name,
            source_path=staged,
            doc_type=doc_type,
            request_id=get_request_id(request),
        )
    finally:
        await asyncio.to_thread(staged.unlink, missing_ok=True)
    return ApiEnvelope(data=_job_out(job), request_id=get_request_id(request))


SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}

def _job_out(job: TranslationJob) -> TranslationJobOut:
    return TranslationJobOut.model_validate(job)


async def _get_owned_job(
    session: AsyncSession, *, user_id: UUID, job_id: UUID
) -> TranslationJob:
    job = await service.get_translation_job(
        session, user_id=user_id, job_id=job_id
    )
    if job is None:
        raise ApiError(404, "NOT_FOUND", "翻译任务不存在")
    return job


@router.get(
    "/translations/{job_id}",
    response_model=ApiEnvelope[TranslationJobDetailOut],
    operation_id="getTranslationJob",
)
async def get_translation_job_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    job_id: UUID,
) -> ApiEnvelope[TranslationJobDetailOut]:
    job = await _get_owned_job(
        session, user_id=current_user.id, job_id=job_id
    )
    pages = await service.list_job_page_statuses(session, job_id=job_id)
    detail = TranslationJobDetailOut(
        **_job_out(job).model_dump(),
        pages=[TranslationPageStatusOut.model_validate(p) for p in pages],
    )
    return ApiEnvelope(data=detail, request_id=get_request_id(request))


@router.get(
    "/translations/{job_id}/artifact",
    operation_id="downloadTranslationArtifact",
)
async def download_translation_artifact_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    job_id: UUID,
) -> FileResponse:
    job = await _get_owned_job(session, user_id=current_user.id, job_id=job_id)
    if job.artifact_path is None or len(job.artifact_path) == 0:
        raise ApiError(404, "NOT_FOUND", "译文文件尚未生成")
    try:
        artifact = storage.resolve_artifact_path(job.artifact_path)
    except ValueError as error:
        raise ApiError(404, "NOT_FOUND", "译文文件不存在") from error
    if not artifact.is_file():
        raise ApiError(404, "NOT_FOUND", "译文文件不存在")
    stem = re.sub(r"\.pdf$", "", job.filename, flags=re.IGNORECASE).strip("._ ")
    filename = f"{stem or 'translation'}_译文.docx"
    return FileResponse(
        path=artifact,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename,
    )


@router.post(
    "/translations/{job_id}/cancel",
    response_model=ApiEnvelope[TranslationJobOut],
    operation_id="cancelTranslationJob",
)
async def cancel_translation_job_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    job_id: UUID,
) -> ApiEnvelope[TranslationJobOut]:
    job = await service.request_translation_job_cancel(
        session, user_id=current_user.id, job_id=job_id
    )
    if job is None:
        raise ApiError(404, "NOT_FOUND", "翻译任务不存在")
    return ApiEnvelope(data=_job_out(job), request_id=get_request_id(request))


@router.get(
    "/translations/{job_id}/events",
    operation_id="streamTranslationJobEvents",
)
async def stream_translation_job_events(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    broker: JobEventBrokerDep,
    job_id: UUID,
    after: Annotated[int, Query(ge=0)] = 0,
    last_event_id: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    await _get_owned_job(session, user_id=current_user.id, job_id=job_id)
    resume_after = after
    if last_event_id is not None:
        try:
            resume_after = max(after, int(last_event_id))
        except ValueError as error:
            raise ApiError(
                400, "LAST_EVENT_ID_INVALID", "Last-Event-ID 无效"
            ) from error

    async def generate() -> AsyncGenerator[str, None]:
        channel = broker.channel(job_id)
        async for event in channel.subscribe(after=resume_after):
            if event is None:
                yield broker.heartbeat_event(job_id).to_sse()
                continue
            yield event.to_sse()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@router.get(
    "/translations/{job_id}/pages/{page_no}",
    response_model=ApiEnvelope[TranslationPageOut],
    operation_id="getTranslationPage",
)
async def get_translation_page_endpoint(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    job_id: UUID,
    page_no: int,
) -> ApiEnvelope[TranslationPageOut]:
    if page_no < 1:
        raise ApiError(404, "NOT_FOUND", "页码不存在")
    await _get_owned_job(session, user_id=current_user.id, job_id=job_id)
    page = await service.get_translation_page(
        session, user_id=current_user.id, job_id=job_id, page_no=page_no
    )
    if page is None:
        raise ApiError(404, "NOT_FOUND", "页码不存在")
    return ApiEnvelope(
        data=TranslationPageOut.model_validate(page),
        request_id=get_request_id(request),
    )
