from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from app.core.config import get_settings
from app.db.models.run_dispatch_outbox import RunDispatchOutbox
from app.db.session import async_session_factory
from app.repositories.chat.messages import update_assistant_message
from app.repositories.chat.run_events import append_run_event
from app.repositories.chat.runs import list_stalled_runs, mark_run_terminal


async def recover_stalled_runs() -> list[UUID]:
    settings = get_settings()
    requeue: list[UUID] = []
    async with async_session_factory() as session, session.begin():
        runs = await list_stalled_runs(session)
        for run in runs:
            now = datetime.now(UTC)
            if run.attempt_count >= settings.run_max_attempts:
                await mark_run_terminal(
                    session,
                    run_id=run.id,
                    status="failed",
                    error_code="RUN_STALLED",
                    error_message="生成任务多次中断，请重试",
                    now=now,
                )
                await update_assistant_message(
                    session,
                    message_id=run.assistant_message_id,
                    user_id=run.user_id,
                    text="生成任务多次中断，请稍后重试。你的消息已保存。",
                    status="failed",
                    error_code="RUN_STALLED",
                    now=now,
                )
                await append_run_event(
                    session,
                    run_id=run.id,
                    event_type="error",
                    message_id=run.assistant_message_id,
                    data={
                        "code": "RUN_STALLED",
                        "message": "生成任务多次中断，请稍后重试",
                        "retryable": True,
                    },
                    now=now,
                )
                outbox = await session.scalar(
                    select(RunDispatchOutbox).where(RunDispatchOutbox.run_id == run.id),
                )
                if outbox is not None:
                    outbox.dispatch_status = "dispatched"
                    outbox.dispatched_at = now
                    outbox.updated_at = now
                continue

            run.status = "queued"
            run.lease_owner = None
            run.lease_expires_at = None
            run.updated_at = now
            outbox = await session.scalar(
                select(RunDispatchOutbox).where(RunDispatchOutbox.run_id == run.id),
            )
            if outbox is None:
                outbox = RunDispatchOutbox(
                    run_id=run.id,
                    dispatch_status="pending",
                    attempts=0,
                    next_attempt_at=now,
                    created_at=now,
                    updated_at=now,
                )
                session.add(outbox)
            else:
                outbox.dispatch_status = "pending"
                outbox.next_attempt_at = now
                outbox.dispatched_at = None
                outbox.updated_at = now
            requeue.append(run.id)
    return requeue
