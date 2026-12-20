from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from app.schemas.common import CamelModel

TranslationDocType = Literal["paper", "guideline", "textbook", "other"]


class TranslationPageStatusOut(CamelModel):
    page_no: int
    status: str
    attempts: int


class TranslationJobOut(CamelModel):
    id: UUID
    filename: str
    page_count: int
    status: str
    doc_type: str
    source_lang: str
    target_lang: str
    has_text_layer: bool | None
    counters: dict[str, object] | None
    error_code: str | None
    error_message: str | None
    cancel_requested: bool = False
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


class TranslationJobDetailOut(TranslationJobOut):
    pages: list[TranslationPageStatusOut] = Field(default_factory=lambda: [])


class TranslationJobListOut(CamelModel):
    items: list[TranslationJobOut]
    total: int


class TranslationBlockOut(CamelModel):
    model_config = ConfigDict(extra="ignore")

    type: str
    text: str


class TranslationPageOut(CamelModel):
    page_no: int
    status: str
    attempts: int
    source_blocks: list[TranslationBlockOut] | None
    translated_blocks: list[TranslationBlockOut] | None
    verify_report: dict[str, object] | None
    error_code: str | None
    error_message: str | None
