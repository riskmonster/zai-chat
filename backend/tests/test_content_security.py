import json

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import ApiError
from app.services import content_security
from app.services.content_security import (
    ContentSecurityUnavailableError,
    HttpContentSecurityClient,
    WechatAccessTokenProvider,
    check_message_content,
)


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "database_url": "postgresql+asyncpg://unused:unused@127.0.0.1:1/unused",
        "wx_app_id": "test-app-id",
        "wx_app_secret": "test-app-secret",
        "jwt_secret": "test-jwt-secret-that-is-at-least-32-characters",
    }
    values.update(overrides)
    return Settings.model_validate(values)


def build_transport(
    sec_check_responses: list[httpx.Response],
    requests: list[httpx.Request],
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/cgi-bin/token":
            return httpx.Response(
                200, json={"access_token": "test-token", "expires_in": 7200}
            )
        if request.url.path == "/wxa/msg_sec_check":
            return sec_check_responses.pop(0)
        return httpx.Response(404, json={"errcode": 1, "errmsg": "not found"})

    return httpx.MockTransport(handler)


def sec_check_ok(suggest: str = "pass") -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "errcode": 0,
            "errmsg": "ok",
            "result": {"suggest": suggest, "label": 100},
        },
    )


@pytest.fixture
def patched_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        content_security, "get_settings", lambda: make_settings()
    )


async def test_check_text_sends_v2_payload_and_returns_suggest(
    patched_settings: None,
) -> None:
    requests: list[httpx.Request] = []
    transport = build_transport([sec_check_ok("pass")], requests)
    client = HttpContentSecurityClient(
        token_provider=WechatAccessTokenProvider(transport=transport),
        transport=transport,
    )

    suggest = await client.check_text(openid="oTestOpenId", content="你好")

    assert suggest == "pass"
    sec_request = requests[-1]
    assert sec_request.url.path == "/wxa/msg_sec_check"
    assert "access_token=test-token" in str(sec_request.url)
    payload = json.loads(sec_request.content)
    assert payload == {
        "content": "你好",
        "version": 2,
        "scene": 2,
        "openid": "oTestOpenId",
        "title": "用户聊天消息",
    }


async def test_access_token_is_cached_across_checks(
    patched_settings: None,
) -> None:
    requests: list[httpx.Request] = []
    transport = build_transport([sec_check_ok(), sec_check_ok()], requests)
    client = HttpContentSecurityClient(
        token_provider=WechatAccessTokenProvider(transport=transport),
        transport=transport,
    )

    await client.check_text(openid="o1", content="a")
    await client.check_text(openid="o1", content="b")

    token_requests = [r for r in requests if r.url.path == "/cgi-bin/token"]
    assert len(token_requests) == 1


async def test_token_error_triggers_single_token_refresh(
    patched_settings: None,
) -> None:
    requests: list[httpx.Request] = []
    transport = build_transport(
        [
            httpx.Response(200, json={"errcode": 40001, "errmsg": "invalid token"}),
            sec_check_ok("pass"),
        ],
        requests,
    )
    client = HttpContentSecurityClient(
        token_provider=WechatAccessTokenProvider(transport=transport),
        transport=transport,
    )

    suggest = await client.check_text(openid="o1", content="hello")

    assert suggest == "pass"
    token_requests = [r for r in requests if r.url.path == "/cgi-bin/token"]
    assert len(token_requests) == 2


async def test_sec_check_error_raises_unavailable(
    patched_settings: None,
) -> None:
    requests: list[httpx.Request] = []
    transport = build_transport(
        [httpx.Response(200, json={"errcode": 87014, "errmsg": "reach max api daily quota"})],
        requests,
    )
    client = HttpContentSecurityClient(
        token_provider=WechatAccessTokenProvider(transport=transport),
        transport=transport,
    )

    with pytest.raises(ContentSecurityUnavailableError):
        await client.check_text(openid="o1", content="hello")


class FakeSecurityClient:
    def __init__(self, suggest: str | None = None, error: Exception | None = None) -> None:
        self.suggest = suggest
        self.error = error
        self.calls: list[dict[str, str]] = []

    async def check_text(self, *, openid: str, content: str) -> str:
        self.calls.append({"openid": openid, "content": content})
        if self.error is not None:
            raise self.error
        assert self.suggest is not None
        return self.suggest


async def test_check_message_content_rejects_risky() -> None:
    client = FakeSecurityClient(suggest="risky")
    with pytest.raises(ApiError) as captured:
        await check_message_content(openid="o1", content="违规内容", client=client)
    assert captured.value.status_code == 400
    assert captured.value.code == "CONTENT_REJECTED"


async def test_check_message_content_rejects_review() -> None:
    client = FakeSecurityClient(suggest="review")
    with pytest.raises(ApiError):
        await check_message_content(openid="o1", content="可疑内容", client=client)


async def test_check_message_content_allows_pass() -> None:
    client = FakeSecurityClient(suggest="pass")
    await check_message_content(openid="o1", content="正常内容", client=client)
    assert len(client.calls) == 1


async def test_check_message_content_fails_open_on_upstream_error() -> None:
    client = FakeSecurityClient(error=ContentSecurityUnavailableError("down"))
    await check_message_content(openid="o1", content="正常内容", client=client)


async def test_check_message_content_skips_blank() -> None:
    client = FakeSecurityClient(suggest="risky")
    await check_message_content(openid="o1", content="   ", client=client)
    assert client.calls == []

