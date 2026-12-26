from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from app.domains.chat.skill_context import normalize_skill_context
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

    @model_validator(mode="after")
    def _normalize_legacy_skill_context(self) -> Self:
        normalized = normalize_skill_context(self.skill_id, self.sub_skill_id)
        if normalized.is_migrated:
            self.skill_id = normalized.skill_id
            self.sub_skill_id = normalized.sub_skill_id
            self.skill_params = None
        return self


class ConversationPageOut(CamelModel):
    items: list[ConversationOut]
    next_cursor: str | None = None


class CreateConversationRequest(CamelModel):
    title: str | None = Field(default=None, min_length=1, max_length=80)


class UpdateConversationRequest(CamelModel):
    title: str = Field(min_length=1, max_length=80)
