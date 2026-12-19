from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID

from sqlalchemy import case, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.user import User


async def upsert_wechat_user(
    session: AsyncSession,
    *,
    openid: str,
    unionid: str | None,
    privacy_version: str,
    now: datetime | None = None,
) -> User:
    login_at = now if now is not None else datetime.now(UTC)
    statement = (
        insert(User)
        .values(
            openid=openid,
            unionid=unionid,
            privacy_version=privacy_version,
            privacy_accepted_at=login_at,
            last_login_at=login_at,
        )
        .on_conflict_do_update(
            index_elements=[User.openid],
            set_={
                "unionid": unionid,
                "privacy_version": privacy_version,
                "privacy_accepted_at": login_at,
                "last_login_at": login_at,
                "updated_at": func.now(),
            },
        )
        .returning(User)
    )
    result = await session.execute(statement)
    return result.scalar_one()


async def get_user_by_id(session: AsyncSession, user_id: UUID) -> User | None:
    return await session.scalar(select(User).where(User.id == user_id))


RefreshTokenMatch = Literal["current", "previous"]


async def get_user_by_refresh_hash_for_update(
    session: AsyncSession,
    refresh_token_hash: str,
) -> tuple[User, RefreshTokenMatch] | None:
    """Find the user holding ``refresh_token_hash`` as current or previous hash.

    The previous hash is kept for one rotation so a replayed (already rotated
    out) token can be distinguished from a random invalid one: replay means
    the token leaked and the whole session family must be revoked.
    """
    statement = (
        select(
            User,
            case((User.refresh_token_hash == refresh_token_hash, "current"), else_="previous"),
        )
        .where(
            or_(
                User.refresh_token_hash == refresh_token_hash,
                User.prev_refresh_token_hash == refresh_token_hash,
            )
        )
        .with_for_update()
    )
    row = (await session.execute(statement)).first()
    if row is None:
        return None
    user, matched = row
    return user, cast("RefreshTokenMatch", matched)
