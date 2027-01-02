import base64
import json
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.db.models.conversation import Conversation
from app.db.models.message import Message
from app.domains.chat.schemas.message import markdown_message_content
from app.repositories.chat.conversations import (
    create_conversation,
    ensure_default_conversation,
    get_conversation_for_user,
    list_conversations,
    rename_conversation,
    soft_delete_all_conversations,
    soft_delete_conversation,
)
from app.repositories.chat.messages import (
    get_assistant_message,
    insert_assistant_message,
    insert_user_message,
    list_user_messages,
)


def encode_message_cursor(message: Message) -> str:
    payload = {
        "createdAt": message.created_at.isoformat(),
        "id": str(message.id),
    }
    encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(encoded).decode("ascii").rstrip("=")


def decode_message_cursor(cursor: str | None) -> tuple[datetime | None, UUID | None]:
    if cursor is None or not cursor:
        return None, None
    try:
        padding = "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(cursor + padding).decode("utf-8"))
        created_at = datetime.fromisoformat(str(payload["createdAt"]))
        message_id = UUID(str(payload["id"]))
    except (KeyError, ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ApiError(400, "CURSOR_INVALID", "分页游标无效") from error
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    return created_at, message_id


def encode_conversation_cursor(conversation: Conversation) -> str:
    payload = {
        "updatedAt": conversation.updated_at.isoformat(),
        "id": str(conversation.id),
    }
    encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(encoded).decode("ascii").rstrip("=")


def decode_conversation_cursor(cursor: str | None) -> tuple[datetime | None, UUID | None]:
    if cursor is None or not cursor:
        return None, None
    try:
        padding = "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(cursor + padding).decode("utf-8"))
        updated_at = datetime.fromisoformat(str(payload["updatedAt"]))
        conversation_id = UUID(str(payload["id"]))
    except (KeyError, ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ApiError(400, "CURSOR_INVALID", "分页游标无效") from error
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=UTC)
    return updated_at, conversation_id


async def require_conversation(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    user_id: UUID,
) -> Conversation:
    conversation = await get_conversation_for_user(
        session,
        conversation_id=conversation_id,
        user_id=user_id,
    )
    if conversation is None and conversation_id == user_id:
        conversation = await ensure_default_conversation(session, user_id=user_id)
    if conversation is None:
        raise ApiError(404, "CONVERSATION_NOT_FOUND", "会话不存在")
    return conversation


async def list_conversation_page(
    session: AsyncSession,
    *,
    user_id: UUID,
    cursor: str | None,
    limit: int,
) -> tuple[list[Conversation], str | None]:
    before_updated_at, before_id = decode_conversation_cursor(cursor)
    conversations, has_more = await list_conversations(
        session,
        user_id=user_id,
        limit=limit,
        before_updated_at=before_updated_at,
        before_id=before_id,
    )
    next_cursor = (
        encode_conversation_cursor(conversations[-1]) if has_more and conversations else None
    )
    return conversations, next_cursor


async def create_new_conversation(
    session: AsyncSession,
    *,
    user_id: UUID,
    title: str | None,
) -> Conversation:
    return await create_conversation(session, user_id=user_id, title=title)


async def rename_user_conversation(
    session: AsyncSession,
    *,
    conversation: Conversation,
    title: str,
) -> Conversation:
    return await rename_conversation(session, conversation=conversation, title=title)


async def delete_user_conversation(
    session: AsyncSession,
    *,
    conversation: Conversation,
) -> None:
    await soft_delete_conversation(session, conversation=conversation)


async def clear_user_conversations(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> int:
    return await soft_delete_all_conversations(session, user_id=user_id)


async def persist_message(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    client_message_id: UUID,
    text: str,
    request_id: str,
) -> tuple[Message, bool]:
    content: dict[str, object] = {"type": "text", "text": text}
    message, is_created = await insert_user_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=client_message_id,
        content=content,
        request_id=request_id,
        now=datetime.now(UTC),
    )
    if message.content != content:
        raise ApiError(
            409,
            "IDEMPOTENCY_KEY_REUSED",
            "同一 clientMessageId 不能提交不同内容",
        )
    return message, is_created


async def persist_assistant_message(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    user_message_id: UUID,
    client_message_id: UUID | None = None,
    text: str,
    status: str,
    request_id: str,
) -> Message:
    from uuid import NAMESPACE_URL, uuid5

    message_client_id = client_message_id or uuid5(
        NAMESPACE_URL,
        f"assistant:{user_message_id}",
    )
    content = markdown_message_content(text)
    message, _ = await insert_assistant_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=message_client_id,
        content=content,
        status=status,
        request_id=request_id,
        now=datetime.now(UTC),
    )
    return message


async def find_assistant_message(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    user_message_id: UUID,
) -> Message | None:
    from uuid import NAMESPACE_URL, uuid5

    client_message_id = uuid5(NAMESPACE_URL, f"assistant:{user_message_id}")
    return await get_assistant_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=client_message_id,
    )


async def get_message_page(
    session: AsyncSession,
    *,
    user_id: UUID,
    conversation_id: UUID,
    cursor: str | None,
    limit: int,
) -> tuple[list[Message], str | None]:
    before_created_at, before_id = decode_message_cursor(cursor)
    messages, has_more = await list_user_messages(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        limit=limit,
        before_created_at=before_created_at,
        before_id=before_id,
    )
    next_cursor = encode_message_cursor(messages[-1]) if has_more and messages else None
    return messages, next_cursor
