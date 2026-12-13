from uuid import UUID, uuid4

import httpx
from conftest import LAST_LLM_MESSAGES
from sqlalchemy import select

from app.db.models.generation_run import GenerationRun
from app.db.session import async_session_factory
from tests.test_model_config import cleanup_user, login


async def test_skills_catalog_endpoint(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        response = await client.get("/api/v1/skills", headers=headers)
        assert response.status_code == 200, response.text
        items = {item["id"]: item for item in response.json()["data"]["items"]}
        # only ui.visible skills are exposed; internal skills stay hidden
        assert set(items) == {"wear", "food", "home", "travel", "learn"}
        wear = items["wear"]
        assert wear["name"] == "穿搭"
        assert wear["shortLabel"] == "穿"
        assert wear["placeholder"]
        assert wear["suggestions"]
        assert wear["description"] == "按场合、天气和风格，给你能直接照着穿的搭配方案。"
        sub_ids = {sub["id"] for sub in wear["subSkills"]}
        assert "wear-commute" in sub_ids
        commute = next(sub for sub in wear["subSkills"] if sub["id"] == "wear-commute")
        assert commute["placeholder"]
        assert commute["suggestions"]
        assert wear["paramsSchema"]["type"] == "object"
    finally:
        await cleanup_user(openid)


async def test_send_message_with_skill_and_sub_skill(client: httpx.AsyncClient) -> None:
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
                "content": {"type": "text", "text": "明天通勤穿什么"},
                "stream": True,
                "skillId": "wear",
                "subSkillId": "wear-commute",
            },
        )
        assert accepted.status_code == 201, accepted.text
        run_id = accepted.json()["data"]["runId"]

        async with async_session_factory() as session:
            run = await session.get(GenerationRun, UUID(run_id))
        assert run is not None
        assert run.skill_id == "wear"
        assert run.sub_skill_id == "wear-commute"
        assert run.skill_params is not None
        assert run.skill_params["focus"] == "写字楼、通勤路上与差旅场合的得体搭配"
        assert run.skill_params["sub_skill"] == "通勤穿搭"

        system_message = next(m for m in LAST_LLM_MESSAGES if m.role == "system")
        assert "穿搭顾问" in system_message.content
        assert "【技能参数】" in system_message.content
        assert "通勤穿搭" in system_message.content
    finally:
        await cleanup_user(openid)


async def test_send_message_rejects_unknown_sub_skill(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        response = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "测试"},
                "stream": True,
                "skillId": "wear",
                "subSkillId": "wear-nope",
            },
        )
        assert response.status_code == 400
        assert response.json()["code"] == "SKILL_SUB_UNKNOWN"
    finally:
        await cleanup_user(openid)


async def test_send_message_rejects_invalid_params(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        response = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "测试"},
                "stream": True,
                "skillId": "wear",
                "params": {"unexpected": "value"},
            },
        )
        assert response.status_code == 400
        assert response.json()["code"] == "SKILL_PARAMS_INVALID"
    finally:
        await cleanup_user(openid)


async def test_send_message_rejects_params_on_chat(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        response = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "测试"},
                "stream": True,
                "skillId": "chat",
                "params": {"x": 1},
            },
        )
        assert response.status_code == 400
        assert response.json()["code"] == "SKILL_PARAMS_INVALID"
    finally:
        await cleanup_user(openid)


async def test_retry_run_preserves_skill_fields(client: httpx.AsyncClient) -> None:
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
                "content": {"type": "text", "text": "retry me"},
                "stream": True,
                "skillId": "food",
                "subSkillId": "food-home",
            },
        )
        assert accepted.status_code == 201, accepted.text
        run_id = accepted.json()["data"]["runId"]

        retried = await client.post(
            f"/api/v1/runs/{run_id}/retry",
            headers=headers,
            json={},
        )
        assert retried.status_code == 201, retried.text
        new_run_id = retried.json()["data"]["id"]

        async with async_session_factory() as session:
            new_run = await session.scalar(
                select(GenerationRun).where(GenerationRun.id == UUID(new_run_id))
            )
        assert new_run is not None
        assert new_run.skill_id == "food"
        assert new_run.sub_skill_id == "food-home"
        assert new_run.skill_params is not None
        assert new_run.skill_params["focus"] == "按现有食材与口味推荐家常菜做法"
    finally:
        await cleanup_user(openid)
