from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import CamelModel


class ConversationOut(CamelModel):
    id: UUID
    title: str
    last_message_preview: str | None = None
    skill_id: str | None = None
    sub_skill_id: str | None = None
    skill_params: dict[str, object] | None = None
    last_message_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ConversationPageOut(CamelModel):
    items: list[ConversationOut]
    next_cursor: str | None = None


class CreateConversationRequest(CamelModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)


class UpdateConversationRequest(CamelModel):
    title: str = Field(min_length=1, max_length=80)
