"""E2E fixtures: real-HTTP black-box tests against a running backend.

These tests do NOT use the ASGI transport or any in-process fake. They require
a live stack: ``tests.mocks.mock_wechat_server`` on :8010 and ``uvicorn app.main`` on
:8000 (see AGENTS.md local-debug section). Disabled unless ``RUN_E2E=1``.
"""

import os
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
import pytest_asyncio

E2E_BASE_URL = os.environ.get("E2E_BASE_URL", "http://127.0.0.1:8000")
RUN_E2E = os.environ.get("RUN_E2E") == "1"

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not RUN_E2E, reason="set RUN_E2E=1 with a live backend stack"),
]


@pytest_asyncio.fixture
async def e2e_client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(base_url=E2E_BASE_URL, timeout=30.0) as client:
        yield client


async def e2e_login(client: httpx.AsyncClient, openid: str) -> dict[str, Any]:
    response = await client.post(
        "/api/v1/auth/wx-login",
        json={"code": f"code:{openid}", "privacyVersion": "2026-11"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["code"] == 0
    return payload["data"]
