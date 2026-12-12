import logging
import time
from dataclasses import dataclass
from typing import Protocol, cast

import httpx

from app.core.config import get_settings
from app.core.errors import ApiError

logger = logging.getLogger(__name__)

MSG_SEC_CHECK_SCENE_COMMENT = 2
MSG_SEC_CHECK_TITLE = "用户聊天消息"
ACCESS_TOKEN_REFRESH_MARGIN_SECONDS = 300.0
WECHAT_TOKEN_ERROR_CODES = frozenset({40001, 40014, 42001})

CONTENT_REJECTED_MESSAGE = "内容包含违规或敏感信息，请修改后重试"


class ContentSecurityUnavailableError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class AccessTokenCache:
    token: str
    expires_at: float


class WechatAccessTokenProvider:
    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._transport = transport
        self._cache: AccessTokenCache | None = None

    def invalidate(self) -> None:
        self._cache = None

    async def get_token(self, *, force_refresh: bool = False) -> str:
        settings = get_settings()
        if not settings.wx_app_id or not settings.wx_app_secret.get_secret_value():
            raise ContentSecurityUnavailableError("wechat credentials not configured")

        cached = self._cache
        if (
            not force_refresh
            and cached is not None
            and cached.expires_at - time.time() > ACCESS_TOKEN_REFRESH_MARGIN_SECONDS
        ):
            return cached.token

        params = {
            "grant_type": "client_credential",
            "appid": settings.wx_app_id,
            "secret": settings.wx_app_secret.get_secret_value(),
        }
        try:
            async with httpx.AsyncClient(
                timeout=settings.request_timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.get(
                    f"{settings.wx_api_base_url.rstrip('/')}/cgi-bin/token",
                    params=params,
                )
                response.raise_for_status()
                raw_payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise ContentSecurityUnavailableError("wechat access token request failed") from error

        if not isinstance(raw_payload, dict):
            raise ContentSecurityUnavailableError("wechat access token response invalid")
        payload = cast("dict[str, object]", raw_payload)
        errcode = payload.get("errcode")
        if errcode not in (None, 0):
            raise ContentSecurityUnavailableError(f"wechat access token errcode={errcode}")
        token = payload.get("access_token")
        expires_in = payload.get("expires_in")
        if not isinstance(token, str) or not token:
            raise ContentSecurityUnavailableError("wechat access token missing")
        ttl = float(expires_in) if isinstance(expires_in, (int, float)) else 7200.0
        self._cache = AccessTokenCache(token=token, expires_at=time.time() + ttl)
        return token


class ContentSecurityClient(Protocol):
    async def check_text(self, *, openid: str, content: str) -> str:
        """Return the WeChat `suggest` verdict: pass / review / risky."""
        ...


class HttpContentSecurityClient:
    def __init__(
        self,
        token_provider: WechatAccessTokenProvider | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._token_provider = token_provider or WechatAccessTokenProvider(
            transport=transport
        )
        self._transport = transport

    async def check_text(self, *, openid: str, content: str) -> str:
        settings = get_settings()
        body = {
            "content": content,
            "version": 2,
            "scene": MSG_SEC_CHECK_SCENE_COMMENT,
            "openid": openid,
            "title": MSG_SEC_CHECK_TITLE,
        }
        for attempt in range(2):
            token = await self._token_provider.get_token(force_refresh=attempt > 0)
            url = (
                f"{settings.wx_api_base_url.rstrip('/')}/wxa/msg_sec_check"
                f"?access_token={token}"
            )
            try:
                async with httpx.AsyncClient(
                    timeout=settings.request_timeout_seconds,
                    transport=self._transport,
                ) as client:
                    response = await client.post(url, json=body)
                    response.raise_for_status()
                    raw_payload = response.json()
            except (httpx.HTTPError, ValueError) as error:
                raise ContentSecurityUnavailableError(
                    "msg_sec_check request failed"
                ) from error

            if not isinstance(raw_payload, dict):
                raise ContentSecurityUnavailableError("msg_sec_check response invalid")
            payload = cast("dict[str, object]", raw_payload)
            errcode = payload.get("errcode")
            if errcode == 0:
                result = payload.get("result")
                if isinstance(result, dict):
                    suggest = cast("dict[str, object]", result).get("suggest")
                    if isinstance(suggest, str) and suggest:
                        return suggest
                return "pass"
            if errcode in WECHAT_TOKEN_ERROR_CODES and attempt == 0:
                self._token_provider.invalidate()
                continue
            raise ContentSecurityUnavailableError(
                f"msg_sec_check errcode={errcode} errmsg={payload.get('errmsg')}"
            )
        raise ContentSecurityUnavailableError("msg_sec_check token retry exhausted")


_shared_token_provider = WechatAccessTokenProvider()
_shared_client: ContentSecurityClient = HttpContentSecurityClient(
    token_provider=_shared_token_provider
)


async def check_message_content(
    *,
    openid: str,
    content: str,
    client: ContentSecurityClient | None = None,
) -> None:
    """Reject UGC text that WeChat content security flags.

    Upstream failures fail open with a warning so a WeChat API outage does not
    take down chat; verdicts of review/risky are enforced strictly.
    """
    if not content.strip():
        return
    security_client = client if client is not None else _shared_client
    try:
        suggest = await security_client.check_text(openid=openid, content=content)
    except ContentSecurityUnavailableError as error:
        logger.warning("content security check unavailable, allowing message: %s", error)
        return
    if suggest != "pass":
        logger.info("content security rejected suggest=%s", suggest)
        raise ApiError(400, "CONTENT_REJECTED", CONTENT_REJECTED_MESSAGE)
