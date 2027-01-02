from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.conversation import Conversation


async def create_conversation(
    session: AsyncSession,
    *,
    user_id: UUID,
    title: str | None = None,
    conversation_id: UUID | None = None,
    now: datetime | None = None,
) -> Conversation:
    timestamp = now if now is not None else datetime.now(UTC)
    conversation = Conversation(
        **({"id": conversation_id} if conversation_id is not None else {}),
        user_id=user_id,
        title=title if title else "新会话",
        created_at=timestamp,
        updated_at=timestamp,
    )
    session.add(conversation)
    await session.flush()
    return conversation


async def get_conversation_for_user(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    user_id: UUID,
) -> Conversation | None:
    return await session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
            Conversation.deleted_at.is_(None),
        ),
    )


async def ensure_default_conversation(
    session: AsyncSession,
    *,
    user_id: UUID,
    now: datetime | None = None,
) -> Conversation:
    existing = await get_conversation_for_user(
        session,
        conversation_id=user_id,
        user_id=user_id,
    )
    if existing is not None:
        return existing
    return await create_conversation(
        session,
        user_id=user_id,
        title="默认会话",
        conversation_id=user_id,
        now=now,
    )


async def list_conversations(
    session: AsyncSession,
    *,
    user_id: UUID,
    limit: int,
    before_updated_at: datetime | None,
    before_id: UUID | None,
) -> tuple[list[Conversation], bool]:
    statement = select(Conversation).where(
        Conversation.user_id == user_id,
        Conversation.deleted_at.is_(None),
    )
    if before_updated_at is not None and before_id is not None:
        statement = statement.where(
            or_(
                Conversation.updated_at < before_updated_at,
                and_(
                    Conversation.updated_at == before_updated_at,
                    Conversation.id < before_id,
                ),
            ),
        )
    statement = statement.order_by(
        Conversation.updated_at.desc(),
        Conversation.id.desc(),
    ).limit(limit + 1)
    rows = list((await session.scalars(statement)).all())
    has_more = len(rows) > limit
    return rows[:limit], has_more


async def rename_conversation(
    session: AsyncSession,
    *,
    conversation: Conversation,
    title: str,
    now: datetime | None = None,
) -> Conversation:
    timestamp = now if now is not None else datetime.now(UTC)
    conversation.title = title
    conversation.updated_at = timestamp
    await session.flush()
    return conversation


async def soft_delete_conversation(
    session: AsyncSession,
    *,
    conversation: Conversation,
    now: datetime | None = None,
) -> None:
    timestamp = now if now is not None else datetime.now(UTC)
    conversation.deleted_at = timestamp
    conversation.updated_at = timestamp
    await session.flush()


async def soft_delete_all_conversations(
    session: AsyncSession,
    *,
    user_id: UUID,
    now: datetime | None = None,
) -> int:
    timestamp = now if now is not None else datetime.now(UTC)
    result = await session.execute(
        update(Conversation)
        .where(
            Conversation.user_id == user_id,
            Conversation.deleted_at.is_(None),
        )
        .values(deleted_at=timestamp, updated_at=timestamp),
    )
    return int(result.rowcount or 0)


async def touch_conversation(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    preview: str,
    now: datetime | None = None,
) -> None:
    timestamp = now if now is not None else datetime.now(UTC)
    await session.execute(
        update(Conversation)
        .where(Conversation.id == conversation_id)
        .values(
            last_message_preview=preview[:160],
            last_message_at=timestamp,
            updated_at=timestamp,
        ),
    )
