from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.run_dispatch_outbox import RunDispatchOutbox


async def enqueue_run_outbox(
    session: AsyncSession,
    *,
    run_id: UUID,
    now: datetime | None = None,
) -> RunDispatchOutbox:
    timestamp = now if now is not None else datetime.now(UTC)
    row = RunDispatchOutbox(
        run_id=run_id,
        dispatch_status="pending",
        attempts=0,
        next_attempt_at=timestamp,
        created_at=timestamp,
        updated_at=timestamp,
    )
    session.add(row)
    await session.flush()
    return row


async def mark_outbox_dispatched(
    session: AsyncSession,
    *,
    run_id: UUID,
    now: datetime | None = None,
) -> None:
    timestamp = now if now is not None else datetime.now(UTC)
    row = await session.scalar(
        select(RunDispatchOutbox).where(RunDispatchOutbox.run_id == run_id),
    )
    if row is None:
        return
    row.dispatch_status = "dispatched"
    row.dispatched_at = timestamp
    row.updated_at = timestamp
    row.attempts += 1
    await session.flush()


async def list_pending_outbox(
    session: AsyncSession,
    *,
    limit: int = 50,
    now: datetime | None = None,
) -> list[RunDispatchOutbox]:
    timestamp = now if now is not None else datetime.now(UTC)
    rows = await session.scalars(
        select(RunDispatchOutbox)
        .where(
            RunDispatchOutbox.dispatch_status == "pending",
            RunDispatchOutbox.next_attempt_at <= timestamp,
        )
        .order_by(RunDispatchOutbox.created_at)
        .limit(limit),
    )
    return list(rows.all())


async def mark_outbox_retry(
    session: AsyncSession,
    *,
    run_id: UUID,
    next_attempt_at: datetime,
    now: datetime | None = None,
) -> None:
    timestamp = now if now is not None else datetime.now(UTC)
    await session.execute(
        update(RunDispatchOutbox)
        .where(RunDispatchOutbox.run_id == run_id)
        .values(
            attempts=RunDispatchOutbox.attempts + 1,
            next_attempt_at=next_attempt_at,
            updated_at=timestamp,
        ),
    )
