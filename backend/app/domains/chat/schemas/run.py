from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from app.domains.chat.schemas.message import MessageContent, UserMessageContent
from app.schemas.common import CamelModel


class MessageOut(CamelModel):
    id: UUID
    conversation_id: UUID
    role: Literal["user", "assistant", "system", "tool"]
    content: MessageContent
    status: Literal["pending", "streaming", "completed", "cancelled", "failed"]
    error_code: str | None = None
    created_at: datetime
    completed_at: datetime


class MessagePageOut(CamelModel):
    items: list[MessageOut]
    next_cursor: str | None = None


class TranslationJobAcceptedOut(CamelModel):
    job_id: UUID
    file_id: UUID | None = None
    file_name: str
    status: str


class SendMessageRequest(CamelModel):
    client_message_id: UUID
    content: UserMessageContent
    stream: bool = True
    skill_id: str | None = Field(default=None, min_length=1, max_length=64)
    sub_skill_id: str | None = Field(default=None, min_length=1, max_length=64)
    params: dict[str, Any] | None = None
    attachment_ids: list[UUID] | None = Field(default=None, max_length=10)


class SendMessageAcceptedOut(CamelModel):
    user_message: MessageOut
    assistant_message_id: UUID
    run_id: UUID | None = None
    translation_jobs: list[TranslationJobAcceptedOut] | None = None


class RunOut(CamelModel):
    id: UUID
    conversation_id: UUID
    user_message_id: UUID
    assistant_message_id: UUID
    status: Literal["queued", "streaming", "completed", "cancelled", "failed"]
    model_alias: str
    error_code: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


class RetryRunRequest(CamelModel):
    model_alias: str | None = Field(default=None, min_length=1, max_length=64)
