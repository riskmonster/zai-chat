"""Run state helpers shared by the executor and stream pipeline."""

from datetime import UTC, datetime
from uuid import UUID

from app.db.session import async_session_factory
from app.repositories.chat.runs import get_run_by_id


async def stamp_model_alias(run_id: UUID, model_alias: str) -> None:
    async with async_session_factory() as session, session.begin():
        run = await get_run_by_id(session, run_id=run_id)
        if run is not None:
            run.model_alias = model_alias
            run.updated_at = datetime.now(UTC)


async def is_cancel_requested(run_id: UUID) -> bool:
    async with async_session_factory() as session:
        run = await get_run_by_id(session, run_id=run_id)
        return run is not None and run.cancel_requested
