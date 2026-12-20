"""job_events persistence: append-only log mirroring run_events.

``append_job_event`` bumps ``translation_jobs.last_event_sequence`` and
inserts the row inside the caller's transaction; the caller is expected to
also emit ``pg_notify`` (see ``app.core.job_events.publish_job_event``) so
the row and the wakeup commit atomically.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.job_event import JobEvent as JobEventModel
from app.db.models.translation import TranslationJob


class JobEventPersistenceError(Exception):
    pass


async def append_job_event(
    session: AsyncSession,
    *,
    job_id: UUID,
    event_type: str,
    data: dict[str, object],
    now: datetime | None = None,
) -> JobEventModel:
    timestamp = now if now is not None else datetime.now(UTC)
    result = await session.execute(
        update(TranslationJob)
        .where(TranslationJob.id == job_id)
        .values(
            last_event_sequence=TranslationJob.last_event_sequence + 1,
            updated_at=timestamp,
        )
        .returning(TranslationJob.last_event_sequence),
    )
    sequence = result.scalar_one_or_none()
    if sequence is None:
        raise JobEventPersistenceError(f"translation job {job_id} not found")

    model = JobEventModel(
        job_id=job_id,
        sequence=sequence,
        event_type=event_type,
        data=data,
        created_at=timestamp,
    )
    session.add(model)
    await session.flush()
    return model


async def list_job_events(
    session: AsyncSession,
    *,
    job_id: UUID,
    after: int,
    limit: int = 500,
) -> list[JobEventModel]:
    models = (
        await session.scalars(
            select(JobEventModel)
            .where(
                JobEventModel.job_id == job_id,
                JobEventModel.sequence > after,
            )
            .order_by(JobEventModel.sequence)
            .limit(limit),
        )
    ).all()
    return list(models)
