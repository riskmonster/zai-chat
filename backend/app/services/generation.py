import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.db.models.generation_run import GenerationRun
from app.db.models.message import Message
from app.db.session import async_session_factory
from app.repositories.messages import get_message_by_id, update_assistant_message
from app.repositories.runs import (
    create_run,
    get_latest_run_for_user_message,
    get_run_by_id,
    get_run_for_user,
    mark_run_streaming,
    mark_run_terminal,
    request_run_cancel,
)
from app.services.context7 import Context7Client, Context7UnavailableError
from app.services.message import persist_assistant_message, persist_message
from app.services.run_events import RunEventBroker

logger = logging.getLogger(__name__)


async def create_context7_run(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    client_message_id: UUID,
    text: str,
    request_id: str,
) -> tuple[GenerationRun, Message, UUID, bool]:
    if conversation_id != user_id:
        raise ApiError(404, "CONVERSATION_NOT_FOUND", "会话不存在")

    user_message, _ = await persist_message(
        session,
        user_id=user_id,
        client_message_id=client_message_id,
        text=text,
        request_id=request_id,
    )
    existing_run = await get_latest_run_for_user_message(
        session,
        user_id=user_id,
        user_message_id=user_message.id,
    )
    if existing_run is not None:
        return existing_run, user_message, existing_run.assistant_message_id, False

    run_id = uuid4()
    assistant_message = await persist_assistant_message(
        session,
        user_id=user_id,
        user_message_id=user_message.id,
        client_message_id=uuid5(NAMESPACE_URL, f"context7-assistant:{run_id}"),
        text="",
        status="pending",
        request_id=request_id,
    )
    run = await create_run(
        session,
        run_id=run_id,
        user_id=user_id,
        conversation_id=conversation_id,
        user_message_id=user_message.id,
        assistant_message_id=assistant_message.id,
        request_id=request_id,
    )
    return run, user_message, assistant_message.id, True


async def create_retry_run(
    session: AsyncSession,
    *,
    source_run_id: UUID,
    user_id: UUID,
    request_id: str,
) -> tuple[GenerationRun, UUID]:
    source_run = await get_run_for_user(
        session,
        run_id=source_run_id,
        user_id=user_id,
    )
    if source_run is None:
        raise ApiError(404, "RUN_NOT_FOUND", "生成任务不存在")
    if source_run.status in ("queued", "streaming"):
        raise ApiError(409, "RUN_IN_PROGRESS", "生成任务仍在进行中")

    run_id = uuid4()
    assistant_message = await persist_assistant_message(
        session,
        user_id=user_id,
        user_message_id=source_run.user_message_id,
        client_message_id=uuid5(NAMESPACE_URL, f"context7-assistant:{run_id}"),
        text="",
        status="pending",
        request_id=request_id,
    )
    run = await create_run(
        session,
        run_id=run_id,
        user_id=user_id,
        conversation_id=source_run.conversation_id,
        user_message_id=source_run.user_message_id,
        assistant_message_id=assistant_message.id,
        request_id=request_id,
    )
    return run, assistant_message.id


async def cancel_context7_run(
    session: AsyncSession,
    *,
    run_id: UUID,
    user_id: UUID,
) -> GenerationRun:
    run = await request_run_cancel(session, run_id=run_id, user_id=user_id)
    if run is None:
        raise ApiError(404, "RUN_NOT_FOUND", "生成任务不存在")
    if run.status == "cancelled":
        await update_assistant_message(
            session,
            message_id=run.assistant_message_id,
            user_id=user_id,
            text="",
            status="cancelled",
        )
    return run


async def execute_context7_run(
    run_id: UUID,
    context7_client: Context7Client,
    broker: RunEventBroker,
) -> None:
    try:
        prepared = await prepare_run(run_id)
    except RunPreparationError:
        return

    user_id = prepared.user_id
    assistant_message_id = prepared.assistant_message_id
    request_id = prepared.request_id

    await broker.publish(
        run_id=run_id,
        event_type="meta",
        message_id=assistant_message_id,
        data={
            "messageId": str(assistant_message_id),
            "modelAlias": "context7",
            "requestId": request_id,
        },
    )

    try:
        answer = await context7_client.answer(prepared.question, request_id)
    except Context7UnavailableError as error:
        await finish_failed_run(
            run_id=run_id,
            user_id=user_id,
            assistant_message_id=assistant_message_id,
            error=error,
            broker=broker,
        )
        return
    except Exception:
        logger.exception("Unexpected Context7 run failure run_id=%s", run_id)
        await finish_failed_run(
            run_id=run_id,
            user_id=user_id,
            assistant_message_id=assistant_message_id,
            error=Context7UnavailableError(
                code="CONTEXT7_INTERNAL_ERROR",
                message="Context7 生成失败",
                retryable=True,
            ),
            broker=broker,
        )
        return

    completed_at = datetime.now(UTC)
    async with async_session_factory() as session, session.begin():
        current_run = await get_run_by_id(session, run_id=run_id)
        if current_run is None:
            return
        if current_run.cancel_requested:
            await update_assistant_message(
                session,
                message_id=assistant_message_id,
                user_id=user_id,
                text="",
                status="cancelled",
                now=completed_at,
            )
            current_run.status = "cancelled"
            current_run.completed_at = completed_at
            current_run.updated_at = completed_at
            cancelled = True
        else:
            await update_assistant_message(
                session,
                message_id=assistant_message_id,
                user_id=user_id,
                text=answer,
                status="completed",
                now=completed_at,
            )
            current_run.status = "completed"
            current_run.error_code = None
            current_run.error_message = None
            current_run.completed_at = completed_at
            current_run.updated_at = completed_at
            cancelled = False
        await session.flush()

    if cancelled:
        await publish_done(broker, run_id, assistant_message_id, "cancelled", completed_at)
        return

    await broker.publish(
        run_id=run_id,
        event_type="delta",
        message_id=assistant_message_id,
        data={"text": answer},
    )
    await publish_done(broker, run_id, assistant_message_id, "completed", completed_at)


class RunPreparationError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PreparedRun:
    question: str
    user_id: UUID
    assistant_message_id: UUID
    request_id: str


async def prepare_run(
    run_id: UUID,
) -> PreparedRun:
    async with async_session_factory() as session, session.begin():
        run = await get_run_by_id(session, run_id=run_id)
        if run is None:
            return await raise_preparation_error()
        if run.cancel_requested:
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
            return await raise_preparation_error()

        user_message = await get_message_by_id(
            session,
            message_id=run.user_message_id,
            user_id=run.user_id,
        )
        if user_message is None:
            return await raise_preparation_error()

        started = await mark_run_streaming(session, run_id=run_id)
        if not started:
            return await raise_preparation_error()
        await update_assistant_message(
            session,
            message_id=run.assistant_message_id,
            user_id=run.user_id,
            text="",
            status="streaming",
        )
        return PreparedRun(
            question=user_message.content.get("text", ""),
            user_id=run.user_id,
            assistant_message_id=run.assistant_message_id,
            request_id=run.request_id,
        )


async def raise_preparation_error() -> PreparedRun:
    raise RunPreparationError


async def finish_failed_run(
    *,
    run_id: UUID,
    user_id: UUID,
    assistant_message_id: UUID,
    error: Context7UnavailableError,
    broker: RunEventBroker,
) -> None:
    completed_at = datetime.now(UTC)
    fallback_text = "Context7 暂时不可用，请稍后重试。你的消息已保存。"
    async with async_session_factory() as session, session.begin():
        await update_assistant_message(
            session,
            message_id=assistant_message_id,
            user_id=user_id,
            text=fallback_text,
            status="failed",
            error_code=error.code,
            now=completed_at,
        )
        await mark_run_terminal(
            session,
            run_id=run_id,
            status="failed",
            error_code=error.code,
            error_message=error.message,
            now=completed_at,
        )

    await broker.publish(
        run_id=run_id,
        event_type="error",
        message_id=assistant_message_id,
        data={
            "code": error.code,
            "message": error.message,
            "retryable": error.retryable,
        },
    )


async def publish_done(
    broker: RunEventBroker,
    run_id: UUID,
    assistant_message_id: UUID,
    status: str,
    completed_at: datetime,
) -> None:
    await broker.publish(
        run_id=run_id,
        event_type="done",
        message_id=assistant_message_id,
        data={"status": status, "completedAt": completed_at.isoformat()},
    )
