import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import NoReturn, Protocol, cast

import httpx

from app.core.config import get_settings
from app.core.errors import ApiError

logger = logging.getLogger(__name__)

WECHAT_CREDENTIAL_ERROR_CODES = frozenset({40013, 40125, 41002, 41004, 40164})
WECHAT_CODE_ERROR_CODES = frozenset({40029, 40163})


@dataclass(frozen=True, slots=True)
class WechatSession:
    openid: str
    unionid: str | None


class WechatSessionClient(Protocol):
    async def exchange_code(self, code: str) -> WechatSession: ...


def raise_wechat_error(payload: dict[str, object]) -> NoReturn:
    raw_errcode = payload.get("errcode")
    errcode = raw_errcode if isinstance(raw_errcode, int) else None
    raw_errmsg = payload.get("errmsg")
    errmsg = raw_errmsg if isinstance(raw_errmsg, str) else "unknown"
    logger.warning("WeChat jscode2session failed errcode=%s errmsg=%s", errcode, errmsg)

    if errcode in WECHAT_CREDENTIAL_ERROR_CODES:
        raise ApiError(503, "WECHAT_CREDENTIALS_INVALID", "微信登录服务配置异常")
    if errcode in WECHAT_CODE_ERROR_CODES:
        raise ApiError(400, "WX_CODE_INVALID", "微信登录凭证无效或已过期")
    if errcode == 40226:
        raise ApiError(403, "WX_LOGIN_REJECTED", "微信登录被风险控制拦截")
    if errcode == 45011:
        raise ApiError(429, "WECHAT_RATE_LIMITED", "微信登录请求过于频繁，请稍后再试")
    raise ApiError(502, "WECHAT_UPSTREAM_FAILED", "微信登录服务暂时不可用")


class HttpWechatSessionClient:
    def __init__(self) -> None:
        settings = get_settings()
        self._client = httpx.AsyncClient(timeout=settings.request_timeout_seconds)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def exchange_code(self, code: str) -> WechatSession:
        settings = get_settings()
        if not settings.wx_app_id or not settings.wx_app_secret.get_secret_value():
            raise ApiError(503, "WECHAT_NOT_CONFIGURED", "微信登录尚未完成服务端配置")

        params = {
            "appid": settings.wx_app_id,
            "secret": settings.wx_app_secret.get_secret_value(),
            "js_code": code,
            "grant_type": "authorization_code",
        }
        try:
            response = await self._client.get(
                f"{settings.wx_api_base_url.rstrip('/')}/sns/jscode2session",
                params=params,
            )
            response.raise_for_status()
            raw_payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise ApiError(502, "WECHAT_UPSTREAM_UNAVAILABLE", "微信登录服务暂时不可用") from error

        if not isinstance(raw_payload, dict):
            raise ApiError(502, "WECHAT_RESPONSE_INVALID", "微信登录服务返回的数据无效")
        payload = cast("dict[str, object]", raw_payload)
        errcode = payload.get("errcode")
        if errcode not in (None, 0):
            raise_wechat_error(payload)

        openid = payload.get("openid")
        if not isinstance(openid, str) or not openid:
            raise ApiError(502, "WECHAT_RESPONSE_INVALID", "微信登录服务返回的数据无效")

        unionid = payload.get("unionid")
        return WechatSession(
            openid=openid,
            unionid=unionid if isinstance(unionid, str) and unionid else None,
        )


@lru_cache
def get_wechat_client() -> WechatSessionClient:
    return HttpWechatSessionClient()
