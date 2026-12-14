"""Contract tests: API responses conform to docs/api/openapi.yaml."""

from uuid import uuid4

import httpx
import pytest

from tests.contract.openapi_spec import load_spec, response_schema, validate
from tests.helpers import cleanup_user, login

pytestmark = pytest.mark.contract


async def test_wx_login_response_matches_openapi(client: httpx.AsyncClient) -> None:
    spec = load_spec()
    schema = response_schema(spec, "/api/v1/auth/wx-login", "post", "200")

    response = await client.post(
        "/api/v1/auth/wx-login",
        json={"code": f"code:test-{uuid4().hex}", "privacyVersion": "2026-11"},
    )
    assert response.status_code == 200, response.text
    errors = validate(response.json(), schema, spec)
    assert errors == [], "\n".join(errors)


async def test_skills_catalog_response_matches_openapi(
    client: httpx.AsyncClient,
) -> None:
    spec = load_spec()
    schema = response_schema(spec, "/api/v1/skills", "get", "200")

    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        response = await client.get("/api/v1/skills", headers=headers)
        assert response.status_code == 200, response.text
        errors = validate(response.json(), schema, spec)
        assert errors == [], "\n".join(errors)
    finally:
        await cleanup_user(openid)


async def test_send_message_response_matches_openapi(client: httpx.AsyncClient) -> None:
    spec = load_spec()
    schema = response_schema(
        spec,
        "/api/v1/conversations/{conversationId}/messages",
        "post",
        "201",
    )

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
                "content": {"type": "text", "text": "你好"},
                "stream": True,
            },
        )
        assert response.status_code == 201, response.text
        errors = validate(response.json(), schema, spec)
        assert errors == [], "\n".join(errors)
    finally:
        await cleanup_user(openid)
