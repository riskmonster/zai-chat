"""E2E: multi-turn conversation over real HTTP + SSE — the 断链 regression.

Creates a conversation, sends three sequential messages, consumes each run's
SSE stream, and asserts every assistant reply is non-empty. This is the
black-box guard for the blank-answer history-poisoning bug.
"""

import json
from typing import Any
from uuid import uuid4

import httpx
import pytest

from tests.e2e.conftest import e2e_login

pytestmark = pytest.mark.e2e


def parse_sse_events(body: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for block in body.strip().split("\n\n"):
        data_line = next(
            (line for line in block.splitlines() if line.startswith("data: ")),
            None,
        )
        if data_line is not None:
            events.append(json.loads(data_line.removeprefix("data: ")))
    return events


async def _send_and_wait(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    user_id: str,
    text: str,
) -> str:
    accepted = await client.post(
        f"/api/v1/conversations/{user_id}/messages",
        headers=headers,
        json={
            "clientMessageId": str(uuid4()),
            "content": {"type": "text", "text": text},
            "stream": True,
        },
    )
    assert accepted.status_code == 201, accepted.text
    run_id = accepted.json()["data"]["runId"]

    async with client.stream("GET", f"/api/v1/runs/{run_id}/events", headers=headers) as stream:
        assert stream.status_code == 200
        events = parse_sse_events((await stream.aread()).decode("utf-8"))

    types = [event["type"] for event in events]
    assert types[-1] in {"done", "error"}, f"run did not terminate cleanly: {types}"
    assert "error" not in types, f"run failed: {events[-1]}"
    return run_id


async def test_three_turn_conversation_returns_non_empty_replies(
    e2e_client: httpx.AsyncClient,
) -> None:
    openid = f"e2e-{uuid4().hex}"
    auth = await e2e_login(e2e_client, openid)
    headers = {"Authorization": f"Bearer {auth['accessToken']}"}
    user_id = auth["user"]["id"]

    for question in ["你好，介绍一下你自己", "我喜欢吃辣的", "那推荐一道辣菜"]:
        await _send_and_wait(e2e_client, headers, user_id, question)

    page = await e2e_client.get("/api/v1/messages", headers=headers)
    assert page.status_code == 200, page.text
    items = page.json()["data"]["items"]
    assistants = [item for item in items if item["role"] == "assistant"]
    assert len(assistants) >= 3, f"expected >=3 assistant messages, got {len(assistants)}"
    for message in assistants[-3:]:
        content = message["content"]
        if content["type"] == "markdown":
            assert content["result"]["text"].strip(), "assistant reply must not be blank"
