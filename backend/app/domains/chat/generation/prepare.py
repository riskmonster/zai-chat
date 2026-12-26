"""Run preparation: claim a queued run and load its prompt context."""

import os
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.prompts import DEFAULT_SKILL_ID
from app.core.config import get_settings
from app.db.models.generation_run import GenerationRun
from app.db.models.message import Message
from app.db.session import async_session_factory
from app.domains.chat.schemas.message import message_content_to_text
from app.domains.chat.skill_context import normalize_skill_context
from app.repositories.chat.messages import (
    get_message_by_id,
    list_conversation_history,
    update_assistant_message,
)
from app.repositories.chat.runs import claim_run_for_execution, get_run_by_id


class RunPreparationError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PreparedRun:
    run: GenerationRun
    question: str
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
        normalized = normalize_skill_context(
            run.skill_id or DEFAULT_SKILL_ID,
            run.sub_skill_id,
        )
        return PreparedRun(
            run=run,
            question=message_content_to_text(user_message.content),
            history=history,
            user_id=run.user_id,
            conversation_id=run.conversation_id,
            assistant_message_id=run.assistant_message_id,
            request_id=run.request_id,
            skill_id=normalized.skill_id or DEFAULT_SKILL_ID,
            sub_skill_id=normalized.sub_skill_id,
            skill_params=(
                None
                if normalized.is_migrated
                else (dict(run.skill_params) if run.skill_params is not None else None)
            ),
        )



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
