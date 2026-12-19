"""Integration tests for auth session lifecycle edge cases."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
from sqlalchemy import update

from app.core.errors import ApiError
from app.db.models.user import User
from app.db.session import async_session_factory
from app.domains.auth.wechat import WechatSession, get_wechat_client
from app.main import app
from tests.helpers import cleanup_user, login


class _RejectingWechatClient:
    async def exchange_code(self, code: str) -> WechatSession:
        raise ApiError(400, "WX_CODE_INVALID", "微信登录凭证无效或已过期")


async def test_disabled_account_cannot_login(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        await login(client, openid)
        async with async_session_factory() as session, session.begin():
            await session.execute(
                update(User).where(User.openid == openid).values(status="disabled")
            )

        response = await client.post(
            "/api/v1/auth/wx-login",
            json={"code": f"code:{openid}", "privacyVersion": "2026-11"},
        )
        assert response.status_code == 403
        assert response.json()["code"] == "ACCOUNT_DISABLED"
    finally:
        await cleanup_user(openid)


async def test_expired_refresh_token_rejected(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        async with async_session_factory() as session, session.begin():
            await session.execute(
                update(User)
                .where(User.openid == openid)
                .values(refresh_token_expires_at=datetime.now(UTC) - timedelta(seconds=1))
            )

        response = await client.post(
            "/api/v1/auth/refresh",
            json={"refreshToken": auth["refreshToken"]},
        )
        assert response.status_code == 401
        assert response.json()["code"] == "REFRESH_TOKEN_INVALID"
    finally:
        await cleanup_user(openid)


async def test_refresh_keeps_prior_access_token_valid(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        refreshed = await client.post(
            "/api/v1/auth/refresh",
            json={"refreshToken": auth["refreshToken"]},
        )
        assert refreshed.status_code == 200

        # refresh 只轮换 refresh token, tokenVersion 不变, 旧 access token 仍有效
        profile = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {auth['accessToken']}"},
        )
        assert profile.status_code == 200
    finally:
        await cleanup_user(openid)


async def test_invalid_wechat_code_rejected(client: httpx.AsyncClient) -> None:
    app.dependency_overrides[get_wechat_client] = lambda: _RejectingWechatClient()
    response = await client.post(
        "/api/v1/auth/wx-login",
        json={"code": "invalid-code", "privacyVersion": "2026-11"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "WX_CODE_INVALID"


async def test_update_profile_persists_nickname_and_avatar(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}
        avatar_data = "data:image/jpeg;base64,QUJDREVGRw=="

        response = await client.patch(
            "/api/v1/users/me",
            headers=headers,
            json={"nickname": "  小翟  ", "avatarData": avatar_data},
        )
        assert response.status_code == 200, response.text
        body = response.json()["data"]
        assert body["nickname"] == "小翟"
        assert body["avatarUrl"] == avatar_data

        profile = await client.get("/api/v1/users/me", headers=headers)
        assert profile.status_code == 200
        assert profile.json()["data"]["nickname"] == "小翟"
        assert profile.json()["data"]["avatarUrl"] == avatar_data
    finally:
        await cleanup_user(openid)


async def test_update_profile_rejects_invalid_payload(
    client: httpx.AsyncClient,
) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        blank = await client.patch(
            "/api/v1/users/me",
            headers=headers,
            json={"nickname": "   "},
        )
        assert blank.status_code == 400
        assert blank.json()["code"] == "VALIDATION_ERROR"

        bad_avatar = await client.patch(
            "/api/v1/users/me",
            headers=headers,
            json={"avatarData": "https://example.com/a.png"},
        )
        assert bad_avatar.status_code == 400
        assert bad_avatar.json()["code"] == "VALIDATION_ERROR"

        unchanged = await client.get("/api/v1/users/me", headers=headers)
        assert unchanged.json()["data"]["nickname"] == "微信用户"
        assert unchanged.json()["data"]["avatarUrl"] is None
    finally:
        await cleanup_user(openid)


async def test_about_returns_skill_manifest(client: httpx.AsyncClient) -> None:
    openid = f"test-{uuid4().hex}"
    try:
        auth = await login(client, openid)
        headers = {"Authorization": f"Bearer {auth['accessToken']}"}

        response = await client.get("/api/v1/about", headers=headers)
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["name"] == "小翟"
        assert data["version"] == "1.0.0"
        assert data["description"]
        assert "微信" in data["content"]
    finally:
        await cleanup_user(openid)


async def test_about_requires_auth(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/about")
    assert response.status_code == 401
