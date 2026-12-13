import asyncio
import json
from typing import Any
from uuid import UUID, uuid4

import httpx
from sqlalchemy import select

from app.db.models.generation_run import GenerationRun
from app.db.models.user import User
from app.db.session import async_session_factory
from app.main import app


async def cleanup_user(openid: str) -> None:
    from sqlalchemy import delete

    async with async_session_factory() as session, session.begin():
        await session.execute(delete(User).where(User.openid == openid))


async def login(client: httpx.AsyncClient, openid: str) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/auth/wx-login",
        json={"code": f"code:{openid}", "privacyVersion": "2026-11"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    return payload["data"]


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


async def test_run_flow_retry_and_sse_replay(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        user_id = auth["user"]["id"]
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        client_message_id = str(uuid4())
        body = {
            "clientMessageId": client_message_id,
            "content": {"type": "text", "text": "测试异步生成"},
            "stream": True,
        }

        accepted = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json=body,
        )
        assert accepted.status_code == 201, accepted.text
        run_id = accepted.json()["data"]["runId"]

        run = await client.get(f"/api/v1/runs/{run_id}", headers=headers)
        assert run.status_code == 200, run.text
        assert run.json()["data"]["status"] == "completed"

        page = await client.get(f"/api/v1/conversations/{user_id}/messages", headers=headers)
        assert page.status_code == 200, page.text
        items = page.json()["data"]["items"]
        assert [item["role"] for item in items] == ["user", "assistant"]
        assert items[1]["content"]["result"]["text"] == "模拟回答：测试异步生成"

        duplicate = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json=body,
        )
        assert duplicate.status_code == 200
        assert duplicate.json()["data"]["runId"] == run_id

        async with client.stream("GET", f"/api/v1/runs/{run_id}/events", headers=headers) as stream:
            assert stream.status_code == 200
            events = parse_sse_events((await stream.aread()).decode())
        assert [event["type"] for event in events] == ["meta", "usage", "done"]
        assert events[-1]["data"]["status"] == "completed"

        retried = await client.post(f"/api/v1/runs/{run_id}/retry", headers=headers, json={})
        assert retried.status_code == 201, retried.text
        retried_run_id = retried.json()["data"]["id"]
        assert retried_run_id != run_id
        retried_state = await client.get(f"/api/v1/runs/{retried_run_id}", headers=headers)
        assert retried_state.json()["data"]["status"] == "completed"
    finally:
        await cleanup_user(openid)


class BlockingContext7Client:
    def __init__(self, started: asyncio.Event, release: asyncio.Event) -> None:
        self._started = started
        self._release = release

    async def answer(
        self,
        question: str,
        request_id: str | None = None,
        *,
        bypass_cache: bool = False,
    ) -> str:
        _ = question
        _ = request_id
        _ = bypass_cache
        self._started.set()
        await self._release.wait()
        return "取消测试回答"

    async def close(self) -> None:
        return


async def test_cancel_preserves_user_message_and_marks_assistant_cancelled(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    release: asyncio.Event | None = None
    try:
        auth = await login(client, openid)
        user_id = UUID(auth["user"]["id"])
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        started = asyncio.Event()
        release = asyncio.Event()
        blocking_client = BlockingContext7Client(started, release)
        app.state.context7_client = blocking_client

        submit_task = asyncio.create_task(
            client.post(
                f"/api/v1/conversations/{user_id}/messages",
                headers=headers,
                json={
                    "clientMessageId": str(uuid4()),
                    "content": {"type": "text", "text": "取消时保留这条用户消息"},
                    "stream": True,
                    "skillId": "context7-docs",
                },
            ),
        )
        await asyncio.wait_for(started.wait(), timeout=5)
        run_id = await latest_run_id(user_id)

        cancelled = await client.post(f"/api/v1/runs/{run_id}/cancel", headers=headers)
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["data"]["status"] == "cancelled"

        release.set()
        accepted = await asyncio.wait_for(submit_task, timeout=5)
        assert accepted.status_code == 201, accepted.text

        page = await client.get(f"/api/v1/conversations/{user_id}/messages", headers=headers)
        items = page.json()["data"]["items"]
        assert [item["role"] for item in items] == ["user", "assistant"]
        assert items[0]["content"]["text"] == "取消时保留这条用户消息"
        assert items[1]["status"] == "cancelled"
        assert items[1]["content"]["type"] == "markdown"
        assert items[1]["content"]["result"]["text"] == ""
    finally:
        if release is not None:
            release.set()
        await cleanup_user(openid)


async def latest_run_id(user_id: UUID) -> UUID:
    async with async_session_factory() as session:
        run_id = await session.scalar(
            select(GenerationRun.id)
            .where(GenerationRun.user_id == user_id)
            .order_by(GenerationRun.created_at.desc())
            .limit(1),
        )
    assert run_id is not None
    return run_id
