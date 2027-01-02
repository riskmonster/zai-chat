from uuid import UUID, uuid4

import httpx
from sqlalchemy import select

from app.db.models.conversation import Conversation
from app.db.models.generation_run import GenerationRun
from app.db.models.message import Message
from app.db.session import async_session_factory
from tests.helpers import LAST_LLM_MESSAGES, cleanup_user, login


async def test_skills_catalog_endpoint(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        response = await client.get("/api/v1/skills", headers=headers)
        assert response.status_code == 200, response.text
        items = {item["id"]: item for item in response.json()["data"]["items"]}
        # only ui.visible skills are exposed; internal skills stay hidden
        assert set(items) == {"wear", "food", "home", "travel", "learn", "literature"}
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
        literature = items["literature"]
        assert literature["shortLabel"] == "文献"
        literature_sub_ids = {sub["id"] for sub in literature["subSkills"]}
        assert "translate-clinical" in literature_sub_ids
        # entry-step collect form is served by GET /skills/{id}/entry-form,
        # not inlined into the catalog payload.
        assert "greeting" not in literature
        assert "tourSteps" not in literature
        guide = literature["guide"]
        assert guide is not None
        assert guide["title"]
        assert guide["ctaLabel"]
        assert len(guide["steps"]) == 3
        assert all(step["title"] for step in guide["steps"])
        translate = next(
            sub for sub in literature["subSkills"] if sub["id"] == "translate-clinical"
        )
        assert "greeting" not in translate
        assert "tourSteps" not in translate
    finally:
        await cleanup_user(openid)


async def test_skill_entry_form_endpoint(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        # literature declares entry_step -> FormResult payload
        response = await client.get(
            "/api/v1/skills/literature/entry-form", headers=headers
        )
        assert response.status_code == 200, response.text
        form = response.json()["data"]
        assert form is not None
        assert form["title"] == "选择问答范围"
        field_types = {field["key"]: field["type"] for field in form["fields"]}
        assert field_types == {"scope": "cascade", "depth": "select"}
        # flat select options_from is materialized at emit time
        depth = next(f for f in form["fields"] if f["key"] == "depth")
        assert depth["options"]

        # sub-skill resolves through the same entry step
        sub_response = await client.get(
            "/api/v1/skills/literature/entry-form",
            headers=headers,
            params={"subSkillId": "translate-clinical"},
        )
        assert sub_response.status_code == 200, sub_response.text
        assert sub_response.json()["data"] is not None

        # skills without entry_step return null data
        empty = await client.get(
            "/api/v1/skills/wear/entry-form", headers=headers
        )
        assert empty.status_code == 200, empty.text
        assert empty.json()["data"] is None

        # unknown skill also resolves to null
        missing = await client.get(
            "/api/v1/skills/nope/entry-form", headers=headers
        )
        assert missing.status_code == 200, missing.text
        assert missing.json()["data"] is None
    finally:
        await cleanup_user(openid)


async def test_legacy_translate_conversation_is_normalized_on_read_and_send(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        # Migrated legacy bindings always drop skill_params, so the
        # literature cascade SOP emits its first collect form without an LLM
        # call; the chat surface has no collect steps and reaches the LLM.
        cases = [
            ("translate-medical", "literature", "translate-clinical", True),
            ("translate-general", "chat", "chat-write", False),
        ]
        for legacy_sub_id, expected_skill_id, expected_sub_id, expect_form in cases:
            created = await client.post(
                "/api/v1/conversations",
                headers=headers,
                json={"title": "legacy skill"},
            )
            assert created.status_code == 201, created.text
            conversation_id = UUID(created.json()["data"]["id"])

            async with async_session_factory() as session:
                conversation = await session.get(Conversation, conversation_id)
                assert conversation is not None
                conversation.skill_id = "translate"
                conversation.sub_skill_id = legacy_sub_id
                conversation.skill_params = {"target_lang": "English"}
                await session.commit()

            detail = await client.get(
                f"/api/v1/conversations/{conversation_id}",
                headers=headers,
            )
            assert detail.status_code == 200, detail.text
            normalized = detail.json()["data"]
            assert normalized["skillId"] == expected_skill_id
            assert normalized["subSkillId"] == expected_sub_id
            assert normalized["skillParams"] is None

            accepted = await client.post(
                f"/api/v1/conversations/{conversation_id}/messages",
                headers=headers,
                json={
                    "clientMessageId": str(uuid4()),
                    "content": {"type": "text", "text": "继续上一个话题"},
                    "stream": True,
                    "skillId": "translate",
                    "subSkillId": legacy_sub_id,
                    "params": {"target_lang": "English"},
                },
            )
            assert accepted.status_code == 201, accepted.text
            run_id = UUID(accepted.json()["data"]["runId"])

            async with async_session_factory() as session:
                run = await session.get(GenerationRun, run_id)
                assert run is not None
                assert run.skill_id == expected_skill_id
                assert run.sub_skill_id == expected_sub_id
                assert not (run.skill_params or {}).get("target_lang")

            if expect_form:
                async with async_session_factory() as session:
                    assistant = await session.get(Message, run.assistant_message_id)
                    assert assistant is not None
                    assert assistant.content["type"] == "form"
            else:
                system_message = next(
                    message for message in LAST_LLM_MESSAGES if message.role == "system"
                )
                assert "写作与文本加工" in system_message.content

            async with async_session_factory() as session:
                run = await session.get(GenerationRun, run_id)
                assert run is not None
                run.skill_id = "translate"
                run.sub_skill_id = legacy_sub_id
                run.skill_params = {"target_lang": "English"}
                await session.commit()

            retried = await client.post(
                f"/api/v1/runs/{run_id}/retry",
                headers=headers,
                json={},
            )
            assert retried.status_code == 201, retried.text
            retried_run_id = UUID(retried.json()["data"]["id"])

            async with async_session_factory() as session:
                retried_run = await session.get(GenerationRun, retried_run_id)
                assert retried_run is not None
                assert retried_run.skill_id == expected_skill_id
                assert retried_run.sub_skill_id == expected_sub_id
                assert not (retried_run.skill_params or {}).get("target_lang")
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
                "params": {"occasion": "写字楼通勤", "office_dress": "商务休闲"},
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


async def test_conversation_skill_params_persist_and_reset_on_switch(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        user_id = auth["user"]["id"]

        first = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "明天穿什么"},
                "stream": True,
                "skillId": "wear",
                "subSkillId": "wear-commute",
                "params": {"occasion": "写字楼通勤", "weather": "晴天"},
            },
        )
        assert first.status_code == 201, first.text

        conversation = await client.get(
            f"/api/v1/conversations/{user_id}",
            headers=headers,
        )
        assert conversation.status_code == 200, conversation.text
        persisted = conversation.json()["data"]["skillParams"]
        assert persisted is not None
        assert persisted["occasion"] == "写字楼通勤"
        assert persisted["weather"] == "晴天"

        # 第二条消息不带 skillId/params: 沿用会话绑定并累积已收敛参数
        second = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "那换件外套呢"},
                "stream": True,
            },
        )
        assert second.status_code == 201, second.text
        second_run_id = second.json()["data"]["runId"]
        async with async_session_factory() as session:
            second_run = await session.get(GenerationRun, UUID(second_run_id))
        assert second_run is not None
        assert second_run.skill_id == "wear"
        assert second_run.sub_skill_id == "wear-commute"
        assert second_run.skill_params is not None
        assert second_run.skill_params["occasion"] == "写字楼通勤"
        assert second_run.skill_params["weather"] == "晴天"

        # 显式切换技能: 沙箱重置, 旧技能参数不得串入
        third = await client.post(
            f"/api/v1/conversations/{user_id}/messages",
            headers=headers,
            json={
                "clientMessageId": str(uuid4()),
                "content": {"type": "text", "text": "换个话题"},
                "stream": True,
                "skillId": "food",
            },
        )
        assert third.status_code == 201, third.text
        third_run_id = third.json()["data"]["runId"]
        async with async_session_factory() as session:
            third_run = await session.get(GenerationRun, UUID(third_run_id))
        assert third_run is not None
        assert third_run.skill_id == "food"
        assert not (third_run.skill_params or {}).get("occasion")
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
