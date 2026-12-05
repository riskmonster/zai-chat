from datetime import UTC, datetime
from typing import cast
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.generation_run import GenerationRun


async def create_run(
    session: AsyncSession,
    *,
    run_id: UUID | None = None,
    user_id: UUID,
    conversation_id: UUID,
    user_message_id: UUID,
    assistant_message_id: UUID,
    request_id: str,
    now: datetime | None = None,
) -> GenerationRun:
    run = GenerationRun(
        **({"id": run_id} if run_id is not None else {}),
        user_id=user_id,
        conversation_id=conversation_id,
        user_message_id=user_message_id,
        assistant_message_id=assistant_message_id,
        status="queued",
        model_alias="context7",
        request_id=request_id,
        created_at=now if now is not None else datetime.now(UTC),
        updated_at=now if now is not None else datetime.now(UTC),
    )
    session.add(run)
    await session.flush()
    return run


async def get_run_by_id(
    session: AsyncSession,
    *,
    run_id: UUID,
) -> GenerationRun | None:
    return await session.get(GenerationRun, run_id)


async def get_run_for_user(
    session: AsyncSession,
    *,
    run_id: UUID,
    user_id: UUID,
) -> GenerationRun | None:
    return await session.scalar(
        select(GenerationRun).where(
            GenerationRun.id == run_id,
            GenerationRun.user_id == user_id,
        ),
    )


async def get_latest_run_for_user_message(
    session: AsyncSession,
    *,
    user_id: UUID,
    user_message_id: UUID,
) -> GenerationRun | None:
    return await session.scalar(
        select(GenerationRun)
        .where(
            GenerationRun.user_id == user_id,
            GenerationRun.user_message_id == user_message_id,
        )
        .order_by(GenerationRun.created_at.desc())
        .limit(1),
    )


async def mark_run_streaming(
    session: AsyncSession,
    *,
    run_id: UUID,
    now: datetime | None = None,
) -> bool:
    timestamp = now if now is not None else datetime.now(UTC)
    result = await session.execute(
        update(GenerationRun)
        .where(
            GenerationRun.id == run_id,
            GenerationRun.status == "queued",
            GenerationRun.cancel_requested.is_(False),
        )
        .values(status="streaming", updated_at=timestamp),
    )
    return cast("CursorResult[object]", result).rowcount > 0


async def mark_run_terminal(
    session: AsyncSession,
    *,
    run_id: UUID,
    status: str,
    error_code: str | None,
    error_message: str | None,
    now: datetime | None = None,
) -> bool:
    timestamp = now if now is not None else datetime.now(UTC)
    result = await session.execute(
        update(GenerationRun)
        .where(
            GenerationRun.id == run_id,
            GenerationRun.status.in_(("queued", "streaming")),
        )
        .values(
            status=status,
            error_code=error_code,
            error_message=error_message,
            completed_at=timestamp,
            updated_at=timestamp,
        ),
    )
    return cast("CursorResult[object]", result).rowcount > 0


async def request_run_cancel(
    session: AsyncSession,
    *,
    run_id: UUID,
    user_id: UUID,
    now: datetime | None = None,
) -> GenerationRun | None:
    timestamp = now if now is not None else datetime.now(UTC)
    run = await get_run_for_user(session, run_id=run_id, user_id=user_id)
    if run is None:
        return None
    run.cancel_requested = True
    if run.status in ("queued", "streaming"):
        run.status = "cancelled"
        run.completed_at = timestamp
    run.updated_at = timestamp
    await session.flush()
    return run
