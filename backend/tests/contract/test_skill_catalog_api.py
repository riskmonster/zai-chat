"""Contract tests: GET /api/v1/skills catalog shape and coverage.

Guards the frontend-visible contract: the five domain skills are exposed with
complete UI metadata, every visible skill carries sub-skill presets, and ids
stay stable so clients can rely on them.
"""

from uuid import uuid4

import httpx
import pytest

from tests.helpers import cleanup_user, login

pytestmark = pytest.mark.contract

EXPECTED_SKILL_IDS = {"wear", "food", "home", "travel", "learn"}


async def test_skills_endpoint_returns_expected_catalog(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        response = await client.get("/api/v1/skills", headers=headers)
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["code"] == 0
        items = payload["data"]["items"]
        ids = {item["id"] for item in items}
        missing = EXPECTED_SKILL_IDS - ids
        assert not missing, f"missing skills: {missing}"

        for item in items:
            assert item["name"]
            assert item["description"]
            assert item["shortLabel"]
            assert item["placeholder"]
            assert isinstance(item["suggestions"], list)
            assert isinstance(item["paramsSchema"], dict)
            assert isinstance(item["subSkills"], list)

        domain = {item["id"]: item for item in items if item["id"] in EXPECTED_SKILL_IDS}
        for skill_id, item in domain.items():
            assert item["subSkills"], f"{skill_id}: no sub-skill presets"
            for sub in item["subSkills"]:
                assert sub["id"]
                assert sub["name"]
                assert isinstance(sub["suggestions"], list)
    finally:
        await cleanup_user(openid)
