"""Document-translation intent detection and message-bound job dispatch.

When a chat message carries PDF/image attachments and asks for a
Chinese→Japanese document translation, the send path bypasses the LLM run
pipeline entirely: it persists the user message (with attachment refs),
creates one ``translation_jobs`` row per eligible file bound to the
assistant message, and lets the procrastinate worker stream progress through
``job_events``. The assistant message content uses the
``translation_jobs`` envelope so history reloads render the same cards.
"""

import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.db.models.file import File
from app.db.models.message import Message
from app.db.models.translation import TranslationJob
from app.domains.chat.content_security import check_message_content
from app.domains.chat.message import persist_message
from app.domains.translation import service as translation_service
from app.repositories.chat.messages import insert_assistant_message
from app.repositories.files import list_files_for_user

# zh→ja only: the page pipeline (verify/ja_verify/rendering) is built for
# Chinese source to Japanese target. Other directions stay on the LLM path.
_JA_TARGET_LANGS = frozenset({"日本語", "ja", "日语", "日文"})

_TRANSLATION_KEYWORDS = re.compile(
    r"中译日|中日翻译|日中翻译|翻译成日文|翻译为日文|译成日文|译为日文"
    r"|翻成日文|翻为日文|和訳|和文翻訳|日语翻译|日文翻译"
    r"|translate\b[^\n。]{0,60}?\b(?:to|into)\s+(?:japanese|ja)\b"
    r"|chinese\s+to\s+japanese",
    re.IGNORECASE,
)

_DOC_TYPE_MAP = {
    "学术论文": "paper",
    "医学文献": "paper",
    "医学说明书": "guideline",
    "病历": "other",
    "其他": "other",
}


def is_document_translation_request(
    *,
    text: str,
    skill_id: str | None,
    params: Mapping[str, Any] | None,
) -> bool:
    "Deterministic 3-tier intent: keyword hit, or translate skill bound to ja."
    if _TRANSLATION_KEYWORDS.search(text):
        return True
    if skill_id == "translate":
        target = (params or {}).get("target_lang")
        return target is None or str(target) in _JA_TARGET_LANGS
    return False


def resolve_doc_type(params: Mapping[str, Any] | None) -> str:
    raw = str((params or {}).get("doc_type") or "")
    return _DOC_TYPE_MAP.get(raw, "other")


def translation_jobs_content(jobs: list[TranslationJob]) -> dict[str, Any]:
    return {
        "type": "translation_jobs",
        "result": {
            "jobs": [
                {
                    "jobId": str(job.id),
                    "fileId": str(job.file_id) if job.file_id else None,
                    "fileName": job.filename,
                    "status": job.status,
                }
                for job in jobs
            ]
        },
    }


async def load_attachment_files(
    session: AsyncSession,
    *,
    user_id: UUID,
    file_ids: list[UUID],
) -> list[File]:
    files = await list_files_for_user(session, user_id=user_id, file_ids=file_ids)
    by_id = {file.id: file for file in files}
    missing = [str(file_id) for file_id in file_ids if file_id not in by_id]
    if missing:
        raise ApiError(404, "FILE_NOT_FOUND", f"附件不存在: {', '.join(missing)}")
    # Preserve the client-supplied order.
    return [by_id[file_id] for file_id in file_ids]


async def dispatch_document_translation(
    session: AsyncSession,
    *,
    user_id: UUID,
    openid: str,
    conversation_id: UUID,
    client_message_id: UUID,
    text: str,
    files: list[File],
    doc_type: str,
    request_id: str,
) -> tuple[Message, Message, list[TranslationJob], bool]:
    """Persist messages and create one translation job per eligible file.

    Returns ``(user_message, assistant_message, jobs, user_created)``.
    Idempotent on ``client_message_id``: a replay returns the existing
    assistant message without creating duplicate jobs.
    """
    await check_message_content(openid=openid, content=text)
    attachments = [
        {
            "fileId": str(file.id),
            "fileName": file.filename,
            "kind": file.kind,
        }
        for file in files
    ]
    user_message, user_created = await persist_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=client_message_id,
        text=text,
        request_id=request_id,
        attachments=attachments,
    )

    assistant_client_id = uuid5(NAMESPACE_URL, f"assistant:{user_message.id}")
    assistant_message, assistant_created = await insert_assistant_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=assistant_client_id,
        content={"type": "text", "text": ""},
        status="streaming",
        request_id=request_id,
        now=datetime.now(UTC),
    )
    if not assistant_created:
        # Replay: jobs were already created on the first pass.
        existing = _jobs_from_content(assistant_message.content)
        jobs = await _load_jobs(session, existing)
        return user_message, assistant_message, jobs, user_created

    eligible = [file for file in files if file.kind in ("pdf", "image")]
    if not eligible:
        raise ApiError(
            400, "FILE_KIND_UNSUPPORTED", "附件中没有可翻译的 PDF 或图片文件"
        )

    jobs: list[TranslationJob] = []
    for file in eligible:
        job = await translation_service.create_translation_job_for_file(
            session,
            file=file,
            user_id=user_id,
            doc_type=doc_type,
            request_id=request_id,
            message_id=assistant_message.id,
            conversation_id=conversation_id,
        )
        jobs.append(job)

    content = translation_jobs_content(jobs)
    assistant_message.content = content
    await session.commit()
    return user_message, assistant_message, jobs, user_created


def _jobs_from_content(content: dict[str, Any]) -> list[str]:
    result = cast("dict[str, object] | None", content.get("result"))
    if not isinstance(result, dict):
        return []
    jobs = result.get("jobs")
    if not isinstance(jobs, list):
        return []
    return [
        str(entry["jobId"])
        for entry in cast("list[dict[str, object]]", jobs)
        if entry.get("jobId")
    ]


async def _load_jobs(
    session: AsyncSession, job_ids: list[str]
) -> list[TranslationJob]:
    if not job_ids:
        return []
    uuids = [UUID(job_id) for job_id in job_ids]
    result = await session.execute(
        select(TranslationJob).where(TranslationJob.id.in_(uuids))
    )
    by_id = {str(job.id): job for job in result.scalars().all()}
    return [by_id[job_id] for job_id in job_ids if job_id in by_id]
