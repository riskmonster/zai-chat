"""Integration tests: GET /api/v1/corpus/catalog surface."""

from uuid import uuid4

import httpx

from tests.helpers import cleanup_user, login


async def test_corpus_catalog_endpoint(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        response = await client.get("/api/v1/corpus/catalog", headers=headers)
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["code"] == 0
        disciplines = payload["data"]["disciplines"]
        assert disciplines, "corpus catalog must expose at least one discipline"
        names = {item["name"] for item in disciplines}
        assert "内科学" in names or "内科" in names
        total = sum(len(item["items"]) for item in disciplines)
        assert total > 0
        for item in disciplines[0]["items"]:
            assert item["kind"] in {
                "textbook",
                "guideline",
                "paper",
                "drug-label",
                "surveillance",
                "wiki",
                "other",
            }
            assert item["title"]
            assert item["lang"] in {"zh", "ja", "en"}
            assert item.get("year") is None or isinstance(item["year"], int)
    finally:
        await cleanup_user(openid)
