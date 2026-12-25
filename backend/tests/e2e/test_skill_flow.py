"""E2E: skill catalog + skill-scoped message over real HTTP."""

from uuid import uuid4

import httpx
import pytest

from tests.e2e.conftest import e2e_login

pytestmark = pytest.mark.e2e


async def test_skill_catalog_and_scoped_message(e2e_client: httpx.AsyncClient) -> None:
    openid = f"e2e-{uuid4().hex}"
    auth = await e2e_login(e2e_client, openid)
    headers = {"Authorization": f"Bearer {auth['accessToken']}"}
    user_id = auth["user"]["id"]

    catalog = await e2e_client.get("/api/v1/skills", headers=headers)
    assert catalog.status_code == 200, catalog.text
    skill_ids = {item["id"] for item in catalog.json()["data"]["items"]}
    assert "wear" in skill_ids

    accepted = await e2e_client.post(
        f"/api/v1/conversations/{user_id}/messages",
        headers=headers,
        json={
            "clientMessageId": str(uuid4()),
            "content": {"type": "text", "text": "通勤穿搭怎么搭"},
            "stream": True,
            "skillId": "wear",
            "subSkillId": "wear-commute",
        },
    )
    assert accepted.status_code == 201, accepted.text
    run_id = accepted.json()["data"]["runId"]

    run = await e2e_client.get(f"/api/v1/runs/{run_id}", headers=headers)
    assert run.status_code == 200, run.text
    assert run.json()["data"]["status"] in {
        "queued",
        "streaming",
        "completed",
        "failed",
    }

    conversation_id = accepted.json()["data"]["userMessage"]["conversationId"]
    conversation = await e2e_client.get(
        f"/api/v1/conversations/{conversation_id}", headers=headers
    )
    assert conversation.status_code == 200, conversation.text
    conv_data = conversation.json()["data"]
    assert conv_data["skillId"] == "wear"
    assert conv_data["subSkillId"] == "wear-commute"
