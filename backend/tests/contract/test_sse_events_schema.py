"""Contract tests: SSE wire format conforms to docs/api/sse-events.md.

Asserts the envelope guarantees clients rely on: ``id`` equals ``sequence``,
every ``data`` payload is single-line JSON carrying ``type``/``runId``,
``delta`` exposes ``data.text``, ``error`` carries ``code``/``message``/
``retryable``, and exactly one terminal event closes the stream.
"""

import json
from typing import Any, cast
from uuid import uuid4

import httpx
import pytest

from tests.helpers import cleanup_user, login

pytestmark = pytest.mark.contract

ALLOWED_EVENT_TYPES = {"meta", "delta", "usage", "tool", "done", "error", "heartbeat"}
TERMINAL_TYPES = {"done", "error"}


def parse_sse_frames(body: str) -> list[dict[str, Any]]:
    frames: list[dict[str, Any]] = []
    for block in body.strip().split("\n\n"):
        frame: dict[str, Any] = {}
        for line in block.splitlines():
            if line.startswith("id: "):
                frame["id"] = line.removeprefix("id: ")
            elif line.startswith("event: "):
                frame["event"] = line.removeprefix("event: ")
            elif line.startswith("data: "):
                frame["data"] = json.loads(line.removeprefix("data: "))
        if "data" in frame:
            frames.append(frame)
    return frames


async def test_run_event_stream_matches_sse_contract(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "SSE 契约测试"},
                "stream": True,
            },
        )
        assert accepted.status_code == 201, accepted.text
        run_id = accepted.json()["data"]["runId"]

        async with client.stream("GET", f"/api/v1/runs/{run_id}/events", headers=headers) as stream:
            assert stream.status_code == 200
            assert stream.headers["content-type"].startswith("text/event-stream")
            frames = parse_sse_frames((await stream.aread()).decode())

        assert frames, "expected at least one SSE frame"
        sequences: list[int] = []
        for frame in frames:
            payload = cast(dict[str, Any], frame["data"])
            assert payload["type"] in ALLOWED_EVENT_TYPES
            assert payload["runId"] == run_id
            assert isinstance(payload["sequence"], int)
            if "id" in frame:
                assert frame["id"] == str(payload["sequence"])
            sequences.append(payload["sequence"])
            event_type = payload["type"]
            if event_type == "delta":
                assert isinstance(payload["data"]["text"], str)
            if event_type == "error":
                error = cast(dict[str, Any], payload["data"])
                assert isinstance(error["code"], str)
                assert isinstance(error["message"], str)
                assert isinstance(error["retryable"], bool)

        assert sequences == sorted(sequences), "events must be sequence-ordered"
        terminal = [f for f in frames if f["data"]["type"] in TERMINAL_TYPES]
        assert len(terminal) == 1, "stream must end with exactly one terminal event"
        assert frames[-1]["data"]["type"] in TERMINAL_TYPES
        assert frames[0]["data"]["type"] == "meta"
    finally:
        await cleanup_user(openid)
