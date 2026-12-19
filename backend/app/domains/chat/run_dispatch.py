import logging
from collections.abc import Awaitable, Callable
from typing import Protocol
from uuid import UUID

from app.db.session import async_session_factory
from app.domains.chat.run_jobs import enqueue_generation_run
from app.repositories.chat.run_outbox import mark_outbox_dispatched

logger = logging.getLogger(__name__)


class RunDispatcher(Protocol):
    async def dispatch(self, run_id: UUID) -> None: ...


class QueueRunDispatcher:
    async def dispatch(self, run_id: UUID) -> None:
        try:
            await enqueue_generation_run(run_id)
        except Exception:
            logger.exception("Failed to dispatch run_id=%s; outbox recovery will retry", run_id)
            return

        async with async_session_factory() as session, session.begin():
            await mark_outbox_dispatched(session, run_id=run_id)


class InlineRunDispatcher:
    def __init__(self, execute: Callable[[UUID], Awaitable[None]]) -> None:
        self._execute = execute

    async def dispatch(self, run_id: UUID) -> None:
        await self._execute(run_id)
