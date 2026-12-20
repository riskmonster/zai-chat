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
from app.domains.chat.message import persist_assistant_message, persist_message
from app.domains.translation import service as translation_service
from app.repositories.chat.messages import (
    get_latest_user_message,
    insert_assistant_message,
)
from app.repositories.files import list_files_for_user

# zh→ja only: the page pipeline (transcribe/translate/verify/ja_verify/
# rendering) prompts are hardcoded Chinese source to Japanese target. Every
# other language pair stays on the LLM run path, which receives attachment
# text via ``files.extracted_text`` context injection.
_JA_TARGET_LANGS = frozenset({"日本語", "ja", "日语", "日文"})
_ZH_SOURCE_LANGS = frozenset({"中文", "自动识别", "zh"})

_TRANSLATION_KEYWORDS = re.compile(
    r"中译日|中日翻译|日中翻译|翻译成日文|翻译为日文|译成日文|译为日文"
    r"|翻成日文|翻为日文|和訳|和文翻訳|日语翻译|日文翻译"
    r"|translate\b[^\n。]{0,60}?\b(?:to|into)\s+(?:japanese|ja)\b"
    r"|chinese\s+to\s+japanese",
    re.IGNORECASE,
)

# Explicit non-ja directions. Anything matching here can never be served by
# the zh→ja page pipeline, so the send path answers with a deterministic
# notice instead of letting the LLM improvise a document translation.
_UNSUPPORTED_DIRECTION_RE = re.compile(
    # X译Y where the pair is not zh→ja: non-Chinese source, or Chinese source
    # to a non-Japanese target (中译日 is excluded on purpose).
    r"[英日韩法德西]译[中英日韩法德西]"
    r"|中译[英韩法德西]"
    # 译成/翻译成 + non-Japanese language name.
    r"|(?:翻译成|翻成|翻为|翻译为|译成|译为)\s*"
    r"(?:英文|英语|韩文|韩语|法文|法语|德文|德语|西班牙文|西班牙语|中文|汉语)"
    # English patterns: any pair that is not chinese→japanese.
    r"|\btranslate\b[^\n。]{0,60}?\b(?:to|into)\s+"
    r"(?:english|korean|french|german|spanish|chinese)\b"
    r"|\b(?:english|korean|french|german|spanish|japanese)\s+to\s+"
    r"(?:chinese|english|korean|french|german|spanish)\b",
    re.IGNORECASE,
)

# Loose translation intent used only together with a configured non-ja
# ``target_lang`` (form submissions carry no natural-language direction).
_GENERIC_TRANSLATION_RE = re.compile(r"翻译|译|translate", re.IGNORECASE)

_UNSUPPORTED_NOTICE = (
    "文档翻译任务当前仅支持「中文 → 日文」语向"
    "{target}方向的整篇文档翻译暂不支持。"
    "附件已保存，可继续用于常规问答；如需翻译请改用「中译日」重新发送，"
    "或直接粘贴文本使用翻译技能。"
)

_DOC_TYPE_MAP = {
    "学术论文": "paper",
    "医学文献": "paper",
    "医学说明书": "guideline",
    "病历": "other",
    "其他": "other",
    # Canonical enum values pass through unchanged.
    "paper": "paper",
    "guideline": "guideline",
    "textbook": "textbook",
    "other": "other",
}

# Sub-skill fallbacks for bare 「中译日」 sends that carry no doc_type param.
_SUB_SKILL_DOC_TYPE = {
    "translate-medical": "paper",
    "translate-general": "paper",
}


def is_document_translation_request(
    *,
    text: str,
    skill_id: str | None,
    params: Mapping[str, Any] | None,
    explicit_params: Mapping[str, Any] | None = None,
) -> bool:
    """Deterministic intent gate for the zh→ja document job pipeline.

    Direction precedence: this-message ``explicit_params`` (payload.params)
    > fresh ja-direction keywords in ``text`` > sticky conversation params.
    A fresh 「中译日」 therefore beats a stale persisted ``target_lang``, while
    an explicit non-ja ``target_lang`` always vetoes dispatch and falls through
    to the unsupported-direction notice. The translate skill only dispatches
    when ``target_lang`` resolves to ja — an unset target falls through to the
    skill's own collect SOP rather than guessing.
    """
    values = params or {}
    explicit = explicit_params or {}
    target = explicit.get("target_lang")
    if target is None and _TRANSLATION_KEYWORDS.search(text):
        target = "日本語"
    if target is None:
        target = values.get("target_lang")
    source = explicit.get("source_lang", values.get("source_lang"))
    if target is not None and str(target) not in _JA_TARGET_LANGS:
        return False
    if source is not None and str(source) not in _ZH_SOURCE_LANGS:
        return False
    if _UNSUPPORTED_DIRECTION_RE.search(text):
        return False
    if _TRANSLATION_KEYWORDS.search(text):
        return True
    if skill_id == "translate":
        return target is not None and str(target) in _JA_TARGET_LANGS
    return False


def unsupported_document_translation_target(
    *,
    text: str,
    skill_id: str | None,
    params: Mapping[str, Any] | None,
    explicit_params: Mapping[str, Any] | None = None,
) -> str | None:
    """Return the requested non-ja target label, or ``None`` when the message
    is not an unsupported document-translation request.

    Only fires alongside eligible attachments (checked by the caller). An
    explicit this-message ``target_lang`` on the translate skill is
    authoritative; otherwise an explicit non-ja direction in the text wins;
    a sticky conversation ``target_lang`` only counts together with generic
    translation wording so unrelated questions are not misreported.
    """
    values = params or {}
    explicit = explicit_params or {}
    is_translate_skill = skill_id == "translate" or (
        skill_id is not None and skill_id.startswith("translate-")
    )
    explicit_target = explicit.get("target_lang")
    if explicit_target is not None:
        if is_translate_skill and str(explicit_target) not in _JA_TARGET_LANGS:
            return str(explicit_target)
        return None
    match = _UNSUPPORTED_DIRECTION_RE.search(text)
    if match is not None:
        return match.group(0)
    sticky_target = values.get("target_lang")
    if (
        is_translate_skill
        and sticky_target is not None
        and str(sticky_target) not in _JA_TARGET_LANGS
        and _GENERIC_TRANSLATION_RE.search(text)
    ):
        return str(sticky_target)
    return None


def resolve_doc_type(
    params: Mapping[str, Any] | None, *, sub_skill_id: str | None = None
) -> str:
    """Resolve the job doc_type without guessing.

    Explicit ``doc_type`` params win (Chinese labels and canonical enum
    values both accepted); a bound translate sub-skill supplies the next
    best deterministic hint; anything else stays ``other`` — the pipeline
    treats it as generic and never invents a type.
    """
    raw = str((params or {}).get("doc_type") or "").strip()
    resolved = _DOC_TYPE_MAP.get(raw)
    if resolved is not None:
        return resolved
    if sub_skill_id is not None:
        return _SUB_SKILL_DOC_TYPE.get(sub_skill_id, "other")
    return "other"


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


async def load_carried_attachment_files(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
) -> list[File]:
    """One-hop attachment inheritance for follow-up messages.

    When a message carries no ``attachmentIds`` of its own, attachments
    referenced by the most recent user message are inherited — this keeps
    collect-form replies (which resubmit params without files) and direct
    follow-up questions attached to the same documents. Entries already
    flagged ``carried`` never propagate, so inheritance cannot chain beyond
    one hop. Missing/deleted files are skipped silently.
    """
    message = await get_latest_user_message(
        session, user_id=user_id, conversation_id=conversation_id
    )
    if message is None:
        return []
    raw = message.content.get("attachments")
    if not isinstance(raw, list):
        return []
    file_ids: list[UUID] = []
    for entry in cast("list[object]", raw):
        if not isinstance(entry, Mapping):
            continue
        item = cast("Mapping[str, object]", entry)
        if item.get("carried") is True:
            continue
        raw_id = item.get("fileId")
        if not isinstance(raw_id, str):
            continue
        try:
            file_ids.append(UUID(raw_id))
        except ValueError:
            continue
    if not file_ids:
        return []
    files = await list_files_for_user(
        session, user_id=user_id, file_ids=file_ids
    )
    by_id = {file.id: file for file in files}
    return [by_id[file_id] for file_id in file_ids if file_id in by_id]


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
    carried: bool = False,
) -> tuple[Message, Message, list[TranslationJob], bool]:
    """Persist messages and create one translation job per eligible file.

    Returns ``(user_message, assistant_message, jobs, user_created)``.
    Idempotent on ``client_message_id``: a replay returns the existing
    assistant message without creating duplicate jobs.
    """
    await check_message_content(openid=openid, content=text)
    attachments = _attachment_dicts(files, carried=carried)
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


def _attachment_dicts(files: list[File], *, carried: bool) -> list[dict[str, Any]]:
    return [
        {
            "fileId": str(file.id),
            "fileName": file.filename,
            "kind": file.kind,
            **({"carried": True} if carried else {}),
        }
        for file in files
    ]


async def dispatch_unsupported_document_translation(
    session: AsyncSession,
    *,
    user_id: UUID,
    openid: str,
    conversation_id: UUID,
    client_message_id: UUID,
    text: str,
    files: list[File],
    attachments: list[dict[str, Any]],
    target_label: str,
    request_id: str,
) -> tuple[Message, Message, bool]:
    """Persist the user message and answer with a deterministic notice.

    Used when a document-translation request targets a language pair the
    zh→ja job pipeline cannot serve. No LLM run is created; the assistant
    reply states the supported scope so the frontend echoes it verbatim.
    Idempotent on ``client_message_id`` like the job dispatch path.
    """
    await check_message_content(openid=openid, content=text)
    user_message, user_created = await persist_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=client_message_id,
        text=text,
        request_id=request_id,
        attachments=attachments or None,
    )
    target = f"「{target_label}」" if target_label else ""
    assistant_message = await persist_assistant_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        user_message_id=user_message.id,
        text=_UNSUPPORTED_NOTICE.format(target=f"{target} " if target else ""),
        status="completed",
        request_id=request_id,
    )
    await session.commit()
    return user_message, assistant_message, user_created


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
