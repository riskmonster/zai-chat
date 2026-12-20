"""Run preparation: claim a queued run and load its prompt context."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.prompts import DEFAULT_SKILL_ID
from app.core.config import get_settings
from app.db.models.generation_run import GenerationRun
from app.db.models.message import Message
from app.db.session import async_session_factory
from app.domains.chat.schemas.message import message_content_to_text
from app.domains.files.extract import (
    attachment_context_block,
    ensure_extracted_text,
)
from app.repositories.chat.messages import (
    get_message_by_id,
    list_conversation_history,
    update_assistant_message,
)
from app.repositories.chat.runs import claim_run_for_execution, get_run_by_id
from app.repositories.files import get_file_for_user


class RunPreparationError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PreparedRun:
    run: GenerationRun
    question: str
    attachment_context: str
    history: list[Message]
    user_id: UUID
    conversation_id: UUID
    assistant_message_id: UUID
    request_id: str
    skill_id: str
    sub_skill_id: str | None
    skill_params: dict[str, object] | None


async def prepare_run(run_id: UUID) -> PreparedRun:
    settings = get_settings()
    async with async_session_factory() as session, session.begin():
        run = await get_run_by_id(session, run_id=run_id)
        if run is None:
            raise RunPreparationError
        if run.cancel_requested:
            await _finalize_cancelled(session, run)
            raise RunPreparationError

        claimed = await claim_run_for_execution(
            session,
            run_id=run_id,
            lease_owner=f"worker:{os.getpid()}:{uuid4().hex[:8]}",
            lease_seconds=settings.run_worker_lease_seconds,
        )
        if not claimed:
            raise RunPreparationError

        user_message = await get_message_by_id(
            session,
            message_id=run.user_message_id,
            user_id=run.user_id,
        )
        if user_message is None:
            raise RunPreparationError

        history = await list_conversation_history(
            session,
            user_id=run.user_id,
            conversation_id=run.conversation_id,
            limit=settings.llm_context_message_limit,
            exclude_message_id=user_message.id,
        )
        await update_assistant_message(
            session,
            message_id=run.assistant_message_id,
            user_id=run.user_id,
            text="",
            status="streaming",
        )
        attachment_context = await _load_attachment_context(
            session,
            user_message=user_message,
            user_id=run.user_id,
        )
        return PreparedRun(
            run=run,
            question=message_content_to_text(user_message.content),
            attachment_context=attachment_context,
            history=history,
            user_id=run.user_id,
            conversation_id=run.conversation_id,
            assistant_message_id=run.assistant_message_id,
            request_id=run.request_id,
            skill_id=run.skill_id or DEFAULT_SKILL_ID,
            sub_skill_id=run.sub_skill_id,
            skill_params=(dict(run.skill_params) if run.skill_params is not None else None),
        )



async def _load_attachment_context(
    session: AsyncSession,
    *,
    user_message: Message,
    user_id: UUID,
) -> str:
    """Extract stored attachment text for prompt injection.

    Only non-artifact files referenced by the user message are considered;
    artifacts are outputs, not inputs. The combined context is capped at
    ``file_parse_max_chars`` so a batch of large documents cannot blow up
    the prompt budget.
    """
    content = user_message.content
    raw_attachments = content.get("attachments")
    if not isinstance(raw_attachments, list):
        return ""
    settings = get_settings()
    parts: list[str] = []
    total = 0
    for entry in cast("list[object]", raw_attachments):
        if not isinstance(entry, Mapping):
            continue
        item = cast("Mapping[str, object]", entry)
        raw_id = item.get("fileId")
        if not isinstance(raw_id, str):
            continue
        try:
            file_id = UUID(raw_id)
        except ValueError:
            continue
        file = await get_file_for_user(
            session, file_id=file_id, user_id=user_id
        )
        if file is None or file.kind == "artifact":
            continue
        text = await ensure_extracted_text(session, file)
        if not text.strip():
            continue
        block = attachment_context_block(file.filename, text)
        if total + len(block) > settings.file_parse_max_chars:
            break
        parts.append(block)
        total += len(block)
    return "\n\n".join(parts)


async def _finalize_cancelled(session: AsyncSession, run: GenerationRun) -> None:
    completed_at = datetime.now(UTC)
    await update_assistant_message(
        session,
        message_id=run.assistant_message_id,
        user_id=run.user_id,
        text="",
        status="cancelled",
        now=completed_at,
    )
    run.status = "cancelled"
    run.completed_at = completed_at
    run.updated_at = completed_at
    await session.flush()
