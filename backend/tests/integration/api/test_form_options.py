"""Integration tests: POST /api/v1/form-options lazy option resolution."""

from uuid import uuid4

import httpx

from tests.helpers import cleanup_user, login


async def test_form_options_endpoint(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        response = await client.post(
            "/api/v1/form-options",
            headers=headers,
            json={"source": "corpus.disciplines", "selections": {"lang": "中文"}},
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["code"] == 0
        options = payload["data"]["options"]
        assert "内科学" in options
        assert "其他" not in options

        response = await client.post(
            "/api/v1/form-options",
            headers=headers,
            json={
                "source": "corpus.documents",
                "selections": {"lang": "中文", "discipline": "内科学"},
            },
        )
        assert response.status_code == 200, response.text
        documents = response.json()["data"]["options"]
        assert documents, "内科学 zh layer must expose document options"

        bad = await client.post(
            "/api/v1/form-options",
            headers=headers,
            json={"source": "unknown.source", "selections": {}},
        )
        assert bad.status_code == 400
    finally:
        await cleanup_user(openid)
