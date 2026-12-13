import json
from uuid import uuid4

import httpx
from conftest import LAST_LLM_MESSAGES, LAST_RESPONSE_FORMAT

from app.services.llm.structured import (
    envelope_output_instruction,
    markdown_message_content,
    parse_envelope_content,
)
from tests.test_model_config import cleanup_user, login


def test_parse_envelope_content_accepts_markdown() -> None:
    raw = json.dumps(
        {"type": "markdown", "result": {"text": "你好"}},
        ensure_ascii=False,
    )
    content = parse_envelope_content(raw)
    assert content == {"type": "markdown", "result": {"text": "你好"}}


def test_parse_envelope_content_accepts_table_and_form() -> None:
    table = parse_envelope_content(
        json.dumps(
            {
                "type": "table",
                "result": {"columns": ["A", "B"], "rows": [["1", "2"]]},
            }
        )
    )
    assert table is not None
    assert table["type"] == "table"

    form = parse_envelope_content(
        json.dumps(
            {
                "type": "form",
                "result": {
                    "title": "偏好",
                    "submitLabel": "提交",
                    "fields": [
                        {
                            "key": "level",
                            "label": "水平",
                            "type": "select",
                            "required": True,
                            "options": ["初级", "高级"],
                        }
                    ],
                },
            },
            ensure_ascii=False,
        )
    )
    assert form is not None
    assert form["type"] == "form"
    assert form["result"]["submitLabel"] == "提交"


def test_parse_envelope_content_tolerates_code_fence() -> None:
    raw = '```json\n{"type":"markdown","result":{"text":"hi"}}\n```'
    content = parse_envelope_content(raw)
    assert content is not None
    assert content["type"] == "markdown"


def test_parse_envelope_content_rejects_prose_and_bad_schema() -> None:
    assert parse_envelope_content("普通文本回复") is None
    assert parse_envelope_content('{"type":"unknown","result":{}}') is None
    assert parse_envelope_content('{"type":"table","result":{"columns":[]}}') is None
    assert parse_envelope_content('{"type":"form","result":{"fields":[]}}') is None
    assert parse_envelope_content("[]") is None
    assert parse_envelope_content("") is None


def test_markdown_message_content_wraps_raw_text() -> None:
    content = markdown_message_content("raw answer")
    assert content == {"type": "markdown", "result": {"text": "raw answer"}}


def test_envelope_output_instruction_contains_schema() -> None:
    instruction = envelope_output_instruction()
    assert "输出格式要求" in instruction
    assert '"markdown"' in instruction
    assert '"table"' in instruction
    assert '"form"' in instruction


async def test_envelope_skill_persists_structured_content(
    client: httpx.AsyncClient,
) -> None:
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
                "content": {"type": "text", "text": "おはよう"},
                "stream": True,
                "skillId": "learn",
                "subSkillId": "learn-language",
            },
        )
        assert accepted.status_code == 201, accepted.text

        system_message = next(m for m in LAST_LLM_MESSAGES if m.role == "system")
        assert "输出格式要求" in system_message.content
        assert LAST_RESPONSE_FORMAT[-1] == {"type": "json_object"}

        page = await client.get("/api/v1/messages", headers=headers)
        assert page.status_code == 200, page.text
        assistant = next(
            item for item in page.json()["data"]["items"] if item["role"] == "assistant"
        )
        assert assistant["content"]["type"] == "markdown"
        assert "模拟回答" in assistant["content"]["result"]["text"]
    finally:
        await cleanup_user(openid)


async def test_plain_skill_also_uses_envelope(
    client: httpx.AsyncClient,
) -> None:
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
                "content": {"type": "text", "text": "你好"},
                "stream": True,
                "skillId": "chat",
            },
        )
        assert accepted.status_code == 201, accepted.text

        system_message = next(m for m in LAST_LLM_MESSAGES if m.role == "system")
        assert "输出格式要求" in system_message.content
        assert LAST_RESPONSE_FORMAT[-1] == {"type": "json_object"}

        page = await client.get("/api/v1/messages", headers=headers)
        assert page.status_code == 200, page.text
        assistant = next(
            item for item in page.json()["data"]["items"] if item["role"] == "assistant"
        )
        assert assistant["content"]["type"] == "markdown"
        assert assistant["content"]["result"]["text"].startswith("模拟回答")
    finally:
        await cleanup_user(openid)
