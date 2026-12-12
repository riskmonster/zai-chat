# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
"""Run event persistence, pub/sub wake-up, and SSE replay.

Postgres ``run_events`` is the single source of truth. ``RunEventPublisher``
appends rows and emits ``pg_notify`` in the same transaction; ``RunEventBroker``
(listen side, API process only) wakes subscribers via LISTEN/NOTIFY and always
re-reads the table, so a lost notification only costs latency, never data.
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
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.db.models.generation_run import GenerationRun
from app.db.models.run_event import RunEvent as RunEventModel
from app.db.session import async_session_factory
from app.repositories.run_events import append_run_event, count_run_events, list_run_events
from app.repositories.runs import get_run_by_id

logger = logging.getLogger(__name__)

RunEventType = Literal["meta", "skill", "tool", "delta", "usage", "done", "error"]
TERMINAL_EVENT_TYPES = frozenset[RunEventType]({"done", "error"})
RUN_NOTIFY_CHANNEL = "run_events"
TERMINAL_RUN_STATUSES = frozenset({"completed", "cancelled", "failed"})


@dataclass(frozen=True, slots=True)
class RunEvent:
    sequence: int
    type: RunEventType
    run_id: UUID
    message_id: UUID | None
    data: dict[str, object]

    def to_wire_payload(self) -> dict[str, object]:
        return {
            "sequence": self.sequence,
            "type": self.type,
            "runId": str(self.run_id),
            **({"messageId": str(self.message_id)} if self.message_id is not None else {}),
            "data": self.data,
        }

    def to_sse(self) -> str:
        return (
            f"id: {self.sequence}\n"
            f"event: {self.type}\n"
            f"data: {self.to_sse_data()}\n\n"
        )

    def to_sse_data(self) -> str:
        return json.dumps(self.to_wire_payload(), separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class RunEventHeartbeat:
    run_id: UUID

    def to_sse(self) -> str:
        payload = json.dumps(
            {
                "type": "heartbeat",
                "runId": str(self.run_id),
                "serverTime": server_time(),
            },
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return f"event: heartbeat\ndata: {payload}\n\n"


def server_time() -> str:
    return datetime.now(UTC).isoformat()


def _model_to_event(model: RunEventModel) -> RunEvent:
    return RunEvent(
        sequence=model.sequence,
        type=cast("RunEventType", model.event_type),
        run_id=model.run_id,
        message_id=model.message_id,
        data=model.data,
    )


def _notify_dsn() -> str:
    url = make_url(get_settings().database_url).set(drivername="postgresql")
    return url.render_as_string(hide_password=False)


class RunEventPublisher:
    """Appends run events to Postgres; usable from API and worker processes."""

    async def publish(
        self,
        *,
        run_id: UUID,
        event_type: RunEventType,
        message_id: UUID | None = None,
        data: dict[str, object] | None = None,
    ) -> RunEvent:
        async with async_session_factory() as session, session.begin():
            model = await append_run_event(
                session,
                run_id=run_id,
                event_type=event_type,
                message_id=message_id,
                data=data if data is not None else {},
            )
            await session.execute(
                _PG_NOTIFY_STATEMENT,
                {"payload": f"{run_id}:{model.sequence}"},
            )
            return _model_to_event(model)


_PG_NOTIFY_STATEMENT = text("SELECT pg_notify(:channel, :payload)").bindparams(
    channel=RUN_NOTIFY_CHANNEL,
)


class RunEventChannel:
    def __init__(self, broker: "RunEventBroker", run_id: UUID) -> None:
        self._broker = broker
        self._run_id = run_id

    async def subscribe(self, *, after: int) -> AsyncIterator[RunEvent | None]:
        settings = get_settings()
        poll_interval = settings.run_event_poll_interval_seconds
        heartbeat_seconds = settings.run_sse_heartbeat_seconds
        wake = self._broker.register_wake(self._run_id)
        cursor = after
        last_emit = asyncio.get_running_loop().time()
        try:
            while True:
                events, run = await self._fetch(cursor)
                for event in events:
                    cursor = event.sequence
                    last_emit = asyncio.get_running_loop().time()
                    yield event
                    if event.type in TERMINAL_EVENT_TYPES:
                        return
                terminal = run is not None and run.status in TERMINAL_RUN_STATUSES
                if terminal and cursor >= (run.last_event_sequence if run else 0):
                    return
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(wake.wait(), timeout=poll_interval)
                wake.clear()
                now = asyncio.get_running_loop().time()
                if now - last_emit >= heartbeat_seconds:
                    yield None
                    last_emit = now
        finally:
            self._broker.unregister_wake(self._run_id, wake)

    async def _fetch(self, cursor: int) -> tuple[list[RunEvent], GenerationRun | None]:
        async with async_session_factory() as session:
            models = await list_run_events(
                session,
                run_id=self._run_id,
                after=cursor,
            )
            run = await get_run_by_id(session, run_id=self._run_id)
            return [_model_to_event(model) for model in models], run


class RunEventBroker:
    """API-process subscriber fan-out backed by LISTEN/NOTIFY plus DB replay."""

    def __init__(self) -> None:
        self._subscribers: dict[UUID, set[asyncio.Event]] = {}
        self._lock = asyncio.Lock()
        self._connection: asyncpg.Connection | None = None
        self._publisher = RunEventPublisher()

    async def start(self) -> None:
        try:
            connection = await asyncpg.connect(_notify_dsn())
            await connection.add_listener(RUN_NOTIFY_CHANNEL, self._on_notify)
            self._connection = connection
        except Exception:
            logger.exception("run_events LISTEN connection failed; falling back to polling")
            self._connection = None

    async def stop(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is not None:
            try:
                await connection.close()
            except Exception:
                logger.exception("run_events LISTEN connection close failed")

    def _on_notify(
        self,
        _connection: asyncpg.Connection,
        _pid: int,
        _channel: str,
        payload: str,
    ) -> None:
        run_id_text = payload.partition(":")[0]
        try:
            run_id = UUID(run_id_text)
        except ValueError:
            return
        for event in list(self._subscribers.get(run_id, ())):
            event.set()

    def register_wake(self, run_id: UUID) -> asyncio.Event:
        wake = asyncio.Event()
        self._subscribers.setdefault(run_id, set()).add(wake)
        return wake

    def unregister_wake(self, run_id: UUID, wake: asyncio.Event) -> None:
        events = self._subscribers.get(run_id)
        if events is None:
            return
        events.discard(wake)
        if not events:
            self._subscribers.pop(run_id, None)

    async def has_events(self, run_id: UUID) -> bool:
        async with async_session_factory() as session:
            return await count_run_events(session, run_id=run_id) > 0

    def channel(self, run_id: UUID) -> RunEventChannel:
        return RunEventChannel(self, run_id)

    def heartbeat_event(self, run_id: UUID) -> RunEventHeartbeat:
        return RunEventHeartbeat(run_id)

    async def publish(
        self,
        *,
        run_id: UUID,
        event_type: RunEventType,
        message_id: UUID | None = None,
        data: dict[str, object] | None = None,
    ) -> RunEvent:
        return await self._publisher.publish(
            run_id=run_id,
            event_type=event_type,
            message_id=message_id,
            data=data,
        )
