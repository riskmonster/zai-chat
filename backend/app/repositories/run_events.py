from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.generation_run import GenerationRun
from app.db.models.run_event import RunEvent as RunEventModel


class RunEventPersistenceError(Exception):
    pass


async def append_run_event(
    session: AsyncSession,
    *,
    run_id: UUID,
    event_type: str,
    message_id: UUID | None,
    data: dict[str, object],
    now: datetime | None = None,
) -> RunEventModel:
    timestamp = now if now is not None else datetime.now(UTC)
    result = await session.execute(
        update(GenerationRun)
        .where(GenerationRun.id == run_id)
        .values(
            last_event_sequence=GenerationRun.last_event_sequence + 1,
            updated_at=timestamp,
        )
        .returning(GenerationRun.last_event_sequence),
    )
    sequence = result.scalar_one_or_none()
    if sequence is None:
        raise RunEventPersistenceError(f"run {run_id} not found")

    model = RunEventModel(
        run_id=run_id,
        sequence=sequence,
        event_type=event_type,
        message_id=message_id,
        data=data,
        created_at=timestamp,
    )
    session.add(model)
    await session.flush()
    return model


async def list_run_events(
    session: AsyncSession,
    *,
    run_id: UUID,
    after: int,
    limit: int = 200,
) -> list[RunEventModel]:
    models = (
        await session.scalars(
            select(RunEventModel)
            .where(
                RunEventModel.run_id == run_id,
                RunEventModel.sequence > after,
            )
            .order_by(RunEventModel.sequence)
            .limit(limit),
        )
    ).all()
    return list(models)


async def count_run_events(session: AsyncSession, *, run_id: UUID) -> int:
    result = await session.scalar(
        select(GenerationRun.last_event_sequence).where(GenerationRun.id == run_id),
    )
    return result or 0
