# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
"""Translation job event persistence wake-up, replay, and SSE channel.

``job_events`` is the single source of truth for job progress. Events are
appended inside the worker's own transaction together with ``pg_notify``
(see ``publish_job_event``); ``JobEventBroker`` (API process only) wakes
subscribers via LISTEN/NOTIFY and always re-reads the table, so a lost
notification only costs latency, never data.
"""

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID

import asyncpg
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models.job_event import JobEvent as JobEventModel
from app.db.models.translation import TranslationJob
from app.db.session import async_session_factory
from app.repositories.translation.job_events import (
    append_job_event,
    list_job_events,
)

logger = logging.getLogger(__name__)

JobEventType = Literal["job", "page"]
JOB_NOTIFY_CHANNEL = "job_events"
TERMINAL_JOB_STATUSES = frozenset({"completed", "partial", "failed", "cancelled"})


@dataclass(frozen=True, slots=True)
class JobEvent:
    sequence: int
    type: JobEventType
    job_id: UUID
    data: dict[str, object]

    def to_wire_payload(self) -> dict[str, object]:
        return {
            "sequence": self.sequence,
            "type": self.type,
            "jobId": str(self.job_id),
            "data": self.data,
        }

    def to_sse(self) -> str:
        return f"id: {self.sequence}\nevent: {self.type}\ndata: {self.to_sse_data()}\n\n"

    def to_sse_data(self) -> str:
        return json.dumps(self.to_wire_payload(), separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class JobEventHeartbeat:
    job_id: UUID

    def to_sse(self) -> str:
        payload = json.dumps(
            {
                "type": "heartbeat",
                "jobId": str(self.job_id),
                "serverTime": server_time(),
            },
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return f"event: heartbeat\ndata: {payload}\n\n"


def server_time() -> str:
    return datetime.now(UTC).isoformat()


def _model_to_event(model: JobEventModel) -> JobEvent:
    return JobEvent(
        sequence=model.sequence,
        type=cast("JobEventType", model.event_type),
        job_id=model.job_id,
        data=model.data,
    )


def _notify_dsn() -> str:
    url = make_url(get_settings().database_url).set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


async def publish_job_event(
    session: AsyncSession,
    *,
    job_id: UUID,
    event_type: JobEventType,
    data: dict[str, object] | None = None,
) -> JobEventModel:
    """Append a job event and emit pg_notify inside the caller's transaction.

    Must be called before the caller commits so the notification is only
    delivered when the state change is durable.
    """
    model = await append_job_event(
        session,
        job_id=job_id,
        event_type=event_type,
        data=data if data is not None else {},
    )
    await session.execute(
        _PG_NOTIFY_STATEMENT,
        {"payload": f"{job_id}:{model.sequence}"},
    )
    return model


_PG_NOTIFY_STATEMENT = text("SELECT pg_notify(:channel, :payload)").bindparams(
    channel=JOB_NOTIFY_CHANNEL,
)


class JobEventChannel:
    def __init__(self, broker: "JobEventBroker", job_id: UUID) -> None:
        self._broker = broker
        self._job_id = job_id

    async def subscribe(self, *, after: int) -> AsyncIterator[JobEvent | None]:
        settings = get_settings()
        poll_interval = settings.run_event_poll_interval_seconds
        heartbeat_seconds = settings.run_sse_heartbeat_seconds
        wake = self._broker.register_wake(self._job_id)
        cursor = after
        last_emit = asyncio.get_running_loop().time()
        try:
            while True:
                events, job = await self._fetch(cursor)
                for event in events:
                    cursor = event.sequence
                    last_emit = asyncio.get_running_loop().time()
                    yield event
                terminal = job is not None and job.status in TERMINAL_JOB_STATUSES
                if terminal and cursor >= (job.last_event_sequence if job else 0):
                    return
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(wake.wait(), timeout=poll_interval)
                wake.clear()
                now = asyncio.get_running_loop().time()
                if now - last_emit >= heartbeat_seconds:
                    yield None
                    last_emit = now
        finally:
            self._broker.unregister_wake(self._job_id, wake)

    async def _fetch(self, cursor: int) -> tuple[list[JobEvent], TranslationJob | None]:
        async with async_session_factory() as session:
            models = await list_job_events(
                session,
                job_id=self._job_id,
                after=cursor,
            )
            job = await session.scalar(
                select(TranslationJob).where(TranslationJob.id == self._job_id)
            )
            return [_model_to_event(model) for model in models], job


class JobEventBroker:
    """API-process subscriber fan-out backed by LISTEN/NOTIFY plus DB replay."""

    def __init__(self) -> None:
        self._subscribers: dict[UUID, set[asyncio.Event]] = {}
        self._connection: asyncpg.Connection | None = None

    async def start(self) -> None:
        try:
            connection = await asyncpg.connect(_notify_dsn())
            await connection.add_listener(JOB_NOTIFY_CHANNEL, self._on_notify)
            self._connection = connection
        except Exception:
            logger.exception("job_events LISTEN connection failed; falling back to polling")
            self._connection = None

    async def stop(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is not None:
            try:
                await connection.close()
            except Exception:
                logger.exception("job_events LISTEN connection close failed")

    def _on_notify(
        self,
        _connection: asyncpg.Connection,
        _pid: int,
        _channel: str,
        payload: str,
    ) -> None:
        job_id_text = payload.partition(":")[0]
        try:
            job_id = UUID(job_id_text)
        except ValueError:
            return
        for event in list(self._subscribers.get(job_id, ())):
            event.set()

    def register_wake(self, job_id: UUID) -> asyncio.Event:
        wake = asyncio.Event()
        self._subscribers.setdefault(job_id, set()).add(wake)
        return wake

    def unregister_wake(self, job_id: UUID, wake: asyncio.Event) -> None:
        events = self._subscribers.get(job_id)
        if events is None:
            return
        events.discard(wake)
        if not events:
            self._subscribers.pop(job_id, None)

    def channel(self, job_id: UUID) -> JobEventChannel:
        return JobEventChannel(self, job_id)

    def heartbeat_event(self, job_id: UUID) -> JobEventHeartbeat:
        return JobEventHeartbeat(job_id)
