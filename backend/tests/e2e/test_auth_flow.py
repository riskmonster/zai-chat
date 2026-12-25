"""E2E: WeChat login -> token -> authenticated request -> logout over real HTTP."""

from uuid import uuid4

import httpx
import pytest

from tests.e2e.conftest import e2e_login

pytestmark = pytest.mark.e2e


async def test_login_me_logout_flow(e2e_client: httpx.AsyncClient) -> None:
    openid = f"e2e-{uuid4().hex}"
    auth = await e2e_login(e2e_client, openid)
    headers = {"Authorization": f"Bearer {auth['accessToken']}"}

    me = await e2e_client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200, me.text
    me_data = me.json()["data"]
    assert me_data["id"]
    assert me_data["status"] == "active"

    unauthenticated = await e2e_client.get("/api/v1/users/me")
    assert unauthenticated.status_code == 401

    logout = await e2e_client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 204, logout.text
