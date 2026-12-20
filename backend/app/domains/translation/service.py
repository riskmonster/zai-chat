"""Translation job ingest and read model.

Ingest is synchronous and deterministic: validate the PDF, persist the
source artifact, create job + page rows, then hand off to the procrastinate
worker. All page-level pipeline stages run inside ``jobs.py``.
"""

import asyncio
import hashlib
import tempfile
from pathlib import Path
from uuid import UUID, uuid4

import pymupdf
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.document import pdf_pages
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.job_events import publish_job_event
from app.db.models.file import File
from app.db.models.translation import TranslationJob, TranslationPage
from app.domains.files import storage as file_storage
from app.domains.translation import storage
from app.domains.translation.jobs import enqueue_translation_job

_DOC_TYPES = ("paper", "guideline", "textbook", "other")


def inspect_pdf(source: bytes | str | Path) -> tuple[int, bool]:
    try:
        document = pdf_pages.open_pdf(source)
    except (pymupdf.FileDataError, ValueError) as error:
        raise ApiError(400, "INVALID_PDF", "无法解析该 PDF 文件") from error
    try:
        count = pdf_pages.page_count(document)
        if count <= 0:
            raise ApiError(400, "INVALID_PDF", "PDF 不包含任何页面")
        text_layer = pdf_pages.has_text_layer(document)
    finally:
        document.close()
    return count, text_layer


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


async def create_translation_job(
    session: AsyncSession,
    *,
    user_id: UUID,
    filename: str,
    source_path: Path,
    doc_type: str,
    request_id: str,
    file_id: UUID | None = None,
    message_id: UUID | None = None,
    conversation_id: UUID | None = None,
) -> TranslationJob:
    """Ingest an uploaded PDF staged on local disk (streamed by the router)."""
    settings = get_settings()
    file_size = (await asyncio.to_thread(source_path.stat)).st_size
    if file_size > settings.translation_upload_max_bytes:
        raise ApiError(413, "TRANSLATION_TOO_LARGE", "文件超过大小上限，请拆分后重试")
    if file_size == 0:
        raise ApiError(400, "FILE_EMPTY", "文件内容为空")
    if doc_type not in _DOC_TYPES:
        raise ApiError(400, "INVALID_DOC_TYPE", "不支持的文档类型")

    (page_total, text_layer), file_sha256 = await asyncio.gather(
        asyncio.to_thread(inspect_pdf, source_path),
        asyncio.to_thread(_sha256_file, source_path),
    )
    if page_total > settings.translation_max_pages:
        raise ApiError(
            413,
            "TRANSLATION_TOO_MANY_PAGES",
            f"PDF 页数超过上限（{settings.translation_max_pages} 页），请拆分后重试",
        )

    job_id = uuid4()
    stored_path = await storage.store_source_pdf(job_id, source_path)
    job = TranslationJob(
        id=job_id,
        user_id=user_id,
        filename=filename[:255],
        file_sha256=file_sha256,
        source_path=stored_path,
        page_count=page_total,
        doc_type=doc_type,
        has_text_layer=text_layer,
        status="queued",
        request_id=request_id,
        file_id=file_id,
        message_id=message_id,
        conversation_id=conversation_id,
    )
    session.add(job)
    session.add_all(
        TranslationPage(job_id=job_id, page_no=page_no, status="pending")
        for page_no in range(1, page_total + 1)
    )
    await publish_job_event(
        session,
        job_id=job_id,
        event_type="job",
        data={
            "status": "queued",
            "filename": filename[:255],
            "pageCount": page_total,
        },
    )
    await session.commit()
    await enqueue_translation_job(job_id)
    return job


def _image_to_pdf(source: Path) -> Path:
    """Wrap a single image into a one-page PDF so it can reuse the pipeline."""
    pdf_bytes = pdf_pages.image_to_pdf_bytes(source.read_bytes())
    with tempfile.NamedTemporaryFile(
        prefix="translation-image-", suffix=".pdf", delete=False
    ) as tmp:
        tmp.write(pdf_bytes)
        return Path(tmp.name)


async def create_translation_job_for_file(
    session: AsyncSession,
    *,
    file: File,
    user_id: UUID,
    doc_type: str,
    request_id: str,
    message_id: UUID | None = None,
    conversation_id: UUID | None = None,
) -> TranslationJob:
    """Create a translation job from a persisted files row.

    PDFs ingest directly; images are wrapped into a one-page PDF first.
    Other kinds are rejected — they have no page pipeline.
    """
    if file.kind not in ("pdf", "image"):
        raise ApiError(
            400, "FILE_KIND_UNSUPPORTED", "仅支持 PDF 或图片文件创建翻译任务"
        )
    try:
        source = file_storage.resolve_path(file.storage_path)
    except ValueError as error:
        raise ApiError(404, "NOT_FOUND", "文件不存在") from error
    if not source.is_file():
        raise ApiError(404, "NOT_FOUND", "文件不存在")

    tmp_path: Path | None = None
    if file.kind == "image":
        tmp_path = await asyncio.to_thread(_image_to_pdf, source)
        ingest_path = tmp_path
    else:
        ingest_path = source
    try:
        job = await create_translation_job(
            session,
            user_id=user_id,
            filename=file.filename,
            source_path=ingest_path,
            doc_type=doc_type,
            request_id=request_id,
            file_id=file.id,
            message_id=message_id,
            conversation_id=conversation_id,
        )
    finally:
        if tmp_path is not None:
            await asyncio.to_thread(tmp_path.unlink, missing_ok=True)
    return job


async def get_translation_job(
    session: AsyncSession, *, user_id: UUID, job_id: UUID
) -> TranslationJob | None:
    result = await session.execute(
        select(TranslationJob).where(
            TranslationJob.id == job_id, TranslationJob.user_id == user_id
        )
    )
    return result.scalar_one_or_none()


async def list_translation_jobs(
    session: AsyncSession, *, user_id: UUID, limit: int = 20, offset: int = 0
) -> tuple[list[TranslationJob], int]:
    base = select(TranslationJob).where(TranslationJob.user_id == user_id)
    total = (
        await session.execute(select(func.count()).select_from(base.subquery()))
    ).scalar_one()
    rows = (
        (
            await session.execute(
                base.order_by(TranslationJob.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )
    return list(rows), total


_TERMINAL_JOB_STATUSES = frozenset({"completed", "partial", "failed", "cancelled"})


async def request_translation_job_cancel(
    session: AsyncSession, *, user_id: UUID, job_id: UUID
) -> TranslationJob | None:
    """Flag a job for cancellation at the next stage boundary.

    The worker checks ``cancel_requested`` before every pipeline stage and
    finalizes ``cancelled`` itself (status event + bound-message sync), so
    this endpoint only persists the flag. Terminal jobs are returned
    unchanged, making the call idempotent.
    """
    job = await get_translation_job(session, user_id=user_id, job_id=job_id)
    if job is None or job.status in _TERMINAL_JOB_STATUSES:
        return job
    job.cancel_requested = True
    await session.commit()
    return job


async def get_translation_page(
    session: AsyncSession, *, user_id: UUID, job_id: UUID, page_no: int
) -> TranslationPage | None:
    result = await session.execute(
        select(TranslationPage)
        .join(TranslationJob, TranslationJob.id == TranslationPage.job_id)
        .where(
            TranslationPage.job_id == job_id,
            TranslationPage.page_no == page_no,
            TranslationJob.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def list_job_page_statuses(
    session: AsyncSession, *, job_id: UUID
) -> list[TranslationPage]:
    result = await session.execute(
        select(TranslationPage)
        .where(TranslationPage.job_id == job_id)
        .order_by(TranslationPage.page_no)
    )
    return list(result.scalars().all())
