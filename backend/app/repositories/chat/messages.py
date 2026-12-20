from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.message import Message
from app.domains.chat.schemas.message import markdown_message_content


async def insert_user_message(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    client_message_id: UUID,
    content: Mapping[str, object],
    request_id: str,
    now: datetime,
) -> tuple[Message, bool]:
    statement = (
        insert(Message)
        .values(
            user_id=user_id,
            conversation_id=conversation_id,
            client_message_id=client_message_id,
            role="user",
            content=content,
            status="completed",
            request_id=request_id,
            created_at=now,
            completed_at=now,
        )
        .on_conflict_do_nothing(
            index_elements=[
                Message.user_id,
                Message.conversation_id,
                Message.client_message_id,
            ],
        )
        .returning(Message)
    )
    inserted = (await session.execute(statement)).scalar_one_or_none()
    if inserted is not None:
        return inserted, True

    existing = await session.scalar(
        select(Message).where(
            Message.user_id == user_id,
            Message.conversation_id == conversation_id,
            Message.client_message_id == client_message_id,
        ),
    )
    if existing is None:
        raise RuntimeError("idempotent message conflict could not be reconciled")
    return existing, False


async def insert_assistant_message(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    client_message_id: UUID,
    content: Mapping[str, object],
    status: str,
    request_id: str,
    now: datetime,
) -> tuple[Message, bool]:
    statement = (
        insert(Message)
        .values(
            user_id=user_id,
            conversation_id=conversation_id,
            client_message_id=client_message_id,
            role="assistant",
            content=content,
            status=status,
            request_id=request_id,
            created_at=now,
            completed_at=now,
        )
        .on_conflict_do_nothing(
            index_elements=[
                Message.user_id,
                Message.conversation_id,
                Message.client_message_id,
            ],
        )
        .returning(Message)
    )
    inserted = (await session.execute(statement)).scalar_one_or_none()
    if inserted is not None:
        return inserted, True

    existing = await session.scalar(
        select(Message).where(
            Message.user_id == user_id,
            Message.conversation_id == conversation_id,
            Message.client_message_id == client_message_id,
        ),
    )
    if existing is None:
        raise RuntimeError("assistant message conflict could not be reconciled")
    return existing, False


async def get_assistant_message(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    client_message_id: UUID,
) -> Message | None:
    return await session.scalar(
        select(Message).where(
            Message.user_id == user_id,
            Message.conversation_id == conversation_id,
            Message.client_message_id == client_message_id,
        ),
    )


async def get_message_by_id(
    session: AsyncSession,
    *,
    message_id: UUID,
    user_id: UUID,
) -> Message | None:
    return await session.scalar(
        select(Message).where(
            Message.id == message_id,
            Message.user_id == user_id,
        ),
    )


async def update_assistant_message(
    session: AsyncSession,
    *,
    message_id: UUID,
    user_id: UUID,
    text: str,
    status: str,
    error_code: str | None = None,
    now: datetime | None = None,
    content: dict[str, object] | None = None,
) -> Message | None:
    message = await session.scalar(
        select(Message).where(
            Message.id == message_id,
            Message.user_id == user_id,
            Message.role == "assistant",
        ),
    )
    if message is None:
        return None
    timestamp = now or datetime.now(UTC)
    message.content = content if content is not None else markdown_message_content(text)
    message.error_code = error_code
    message.status = status
    message.completed_at = timestamp
    await session.flush()
    return message


async def list_conversation_history(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    limit: int,
    exclude_message_id: UUID | None = None,
) -> list[Message]:
    statement = (
        select(Message)
        .where(
            Message.user_id == user_id,
            Message.conversation_id == conversation_id,
            Message.role.in_(("user", "assistant")),
            Message.status == "completed",
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit)
    )
    if exclude_message_id is not None:
        statement = statement.where(Message.id != exclude_message_id)
    rows = list((await session.scalars(statement)).all())
    rows.reverse()
    return rows


async def get_latest_user_message(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
) -> Message | None:
    return await session.scalar(
        select(Message)
        .where(
            Message.user_id == user_id,
            Message.conversation_id == conversation_id,
            Message.role == "user",
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
    )


async def list_user_messages(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    limit: int,
    before_created_at: datetime | None,
    before_id: UUID | None,
) -> tuple[list[Message], bool]:
    statement = select(Message).where(
        Message.user_id == user_id,
        Message.conversation_id == conversation_id,
    )
    if before_created_at is not None and before_id is not None:
        statement = statement.where(
            or_(
                Message.created_at < before_created_at,
                and_(
                    Message.created_at == before_created_at,
                    Message.id < before_id,
                ),
            ),
        )
    statement = statement.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit + 1)
    rows = list((await session.scalars(statement)).all())
    has_more = len(rows) > limit
    return rows[:limit], has_more
