import asyncio
import json
from collections import OrderedDict
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

RunEventType = Literal["meta", "delta", "usage", "done", "error", "heartbeat"]


@dataclass(frozen=True, slots=True)
class RunEvent:
    sequence: int
    type: RunEventType
    run_id: UUID
    message_id: UUID | None
    data: dict[str, object]

    def to_sse(self) -> str:
        payload = {
            "sequence": self.sequence,
            "type": self.type,
            "runId": str(self.run_id),
            **({"messageId": str(self.message_id)} if self.message_id is not None else {}),
            "data": self.data,
        }
        data = json.dumps(payload, separators=(",", ":"))
        return f"id: {self.sequence}\nevent: {self.type}\ndata: {data}\n\n"


class RunEventChannel:
    def __init__(self) -> None:
        self._events: list[RunEvent] = []
        self._condition = asyncio.Condition()
        self._done = False

    async def publish(self, event: RunEvent) -> None:
        async with self._condition:
            self._events.append(event)
            if event.type in ("done", "error"):
                self._done = True
            self._condition.notify_all()

    def has_events(self) -> bool:
        return bool(self._events)

    async def subscribe(
        self,
        *,
        after: int,
        heartbeat_seconds: float = 15.0,
    ) -> AsyncGenerator[RunEvent | None, None]:
        cursor = 0
        while True:
            timed_out = False
            async with self._condition:
                while cursor >= len(self._events) and not self._done:
                    try:
                        await asyncio.wait_for(
                            self._condition.wait(),
                            timeout=heartbeat_seconds,
                        )
                    except TimeoutError:
                        timed_out = True
                        break
                events = self._events[cursor:]
                cursor = len(self._events)
                done = self._done

            if timed_out and not events:
                yield None
            for event in events:
                if event.sequence > after:
                    yield event
                    if event.type in ("done", "error"):
                        return
            if done:
                return


class RunEventBroker:
    def __init__(self, *, max_channels: int = 1000) -> None:
        self._channels: OrderedDict[UUID, RunEventChannel] = OrderedDict()
        self._sequences: dict[UUID, int] = {}
        self._max_channels = max_channels

    def channel(self, run_id: UUID) -> RunEventChannel:
        channel = self._channels.get(run_id)
        if channel is None:
            channel = RunEventChannel()
            self._channels[run_id] = channel
            self._sequences[run_id] = 0
            while len(self._channels) > self._max_channels:
                oldest, _ = self._channels.popitem(last=False)
                self._sequences.pop(oldest, None)
        else:
            self._channels.move_to_end(run_id)
        return channel

    async def publish(
        self,
        *,
        run_id: UUID,
        event_type: RunEventType,
        message_id: UUID | None = None,
        data: dict[str, object] | None = None,
    ) -> RunEvent:
        channel = self.channel(run_id)
        self._sequences[run_id] = self._sequences.get(run_id, 0) + 1
        event = RunEvent(
            sequence=self._sequences[run_id],
            type=event_type,
            run_id=run_id,
            message_id=message_id,
            data=data or {},
        )
        await channel.publish(event)
        return event

    def has_events(self, run_id: UUID) -> bool:
        return self._channels.get(run_id) is not None and self._channels[run_id].has_events()

    def heartbeat_event(self, run_id: UUID) -> RunEvent:
        self._sequences[run_id] = self._sequences.get(run_id, 0) + 1
        return RunEvent(
            sequence=self._sequences[run_id],
            type="heartbeat",
            run_id=run_id,
            message_id=None,
            data=heartbeat_data(),
        )


def heartbeat_data() -> dict[str, object]:
    return {"serverTime": datetime.now(UTC).isoformat()}
