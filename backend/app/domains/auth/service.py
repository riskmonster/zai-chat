from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_refresh_token,
)
from app.db.models.user import User
from app.domains.auth.schemas import IssuedSession
from app.domains.auth.wechat import WechatSessionClient
from app.repositories.auth.users import (
    get_user_by_id,
    get_user_by_refresh_hash_for_update,
    upsert_wechat_user,
)


async def login_with_wechat(
    session: AsyncSession,
    wechat_client: WechatSessionClient,
    *,
    code: str,
    privacy_version: str,
) -> IssuedSession:
    wechat_session = await wechat_client.exchange_code(code)
    async with session.begin():
        user = await upsert_wechat_user(
            session,
            openid=wechat_session.openid,
            unionid=wechat_session.unionid,
            privacy_version=privacy_version,
        )
        if user.status != "active":
            raise ApiError(403, "ACCOUNT_DISABLED", "当前账号已停用")
        return await issue_session(session, user, rotate_refresh=False)


async def refresh_session(
    session: AsyncSession,
    *,
    refresh_token: str,
) -> IssuedSession:
    async with session.begin():
        match = await get_user_by_refresh_hash_for_update(
            session,
            hash_refresh_token(refresh_token),
        )
        now = datetime.now(UTC)
        if match is None:
            raise ApiError(401, "REFRESH_TOKEN_INVALID", "登录已失效，请重新登录")
        user, matched = match
        if matched == "previous":
            # 已轮换出的旧 token 被重放, 视为泄露并吊销整个会话族。
            # 必须先提交吊销再抛错, 否则事务回滚会让吊销失效。
            user.token_version += 1
            user.refresh_token_hash = None
            user.prev_refresh_token_hash = None
            user.refresh_token_expires_at = None
        elif user.refresh_token_expires_at is None or user.refresh_token_expires_at <= now:
            raise ApiError(401, "REFRESH_TOKEN_INVALID", "登录已失效，请重新登录")
        elif user.status != "active":
            raise ApiError(403, "ACCOUNT_DISABLED", "当前账号已停用")
        else:
            return await issue_session(session, user, rotate_refresh=True)
    # 走到这里只可能是 previous 分支: 吊销已随事务提交, 现在才抛错。
    raise ApiError(401, "REFRESH_TOKEN_REUSED", "登录已失效，请重新登录")


async def issue_session(
    session: AsyncSession,
    user: User,
    *,
    rotate_refresh: bool,
) -> IssuedSession:
    settings = get_settings()
    access_token, access_expires_in = create_access_token(user.id, user.token_version)
    refresh_token, refresh_hash, refresh_expires_at = create_refresh_token()
    if rotate_refresh:
        # 旧 hash 留一代用于重放检测; 新登录开启新会话族, 不继承旧 hash
        user.prev_refresh_token_hash = user.refresh_token_hash
    else:
        user.prev_refresh_token_hash = None
    user.refresh_token_hash = refresh_hash
    user.refresh_token_expires_at = refresh_expires_at
    await session.flush()
    return IssuedSession(
        access_token=access_token,
        access_token_expires_in=access_expires_in,
        refresh_token=refresh_token,
        refresh_token_expires_at=refresh_expires_at,
        refresh_token_expires_in=settings.refresh_token_ttl_seconds,
        user_id=user.id,
        user_nickname=user.nickname,
        user_avatar_url=user.avatar_url,
        user_status=cast(Literal["active", "disabled"], user.status),
        user_created_at=user.created_at,
    )


async def logout_user(session: AsyncSession, user_id: UUID) -> None:
    user = await get_user_by_id(session, user_id)
    if user is None:
        raise ApiError(401, "AUTH_EXPIRED", "登录已失效，请重新登录")
    user.token_version += 1
    user.refresh_token_hash = None
    user.prev_refresh_token_hash = None
    user.refresh_token_expires_at = None
    await session.flush()


async def update_user_profile(
    session: AsyncSession,
    user: User,
    *,
    nickname: str | None,
    avatar_url: str | None,
) -> User:
    if nickname is not None:
        user.nickname = nickname
    if avatar_url is not None:
        user.avatar_url = avatar_url
    await session.flush()
    return user
