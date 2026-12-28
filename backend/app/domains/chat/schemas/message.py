from collections.abc import Mapping
from datetime import datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from pydantic import Field, ValidationError, field_validator, model_validator

from app.schemas.common import CamelModel


class TextContent(CamelModel):
    type: Literal["text"] = "text"
    text: str


class UserMessageContent(TextContent):
    text: str = Field(min_length=1, max_length=16000)

    @field_validator("text")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("message text must not be blank")
        return normalized


class MarkdownBlock(CamelModel):
    type: Literal["markdown"] = "markdown"
    text: str


class CardBlock(CamelModel):
    type: Literal["card"] = "card"
    title: str
    body: str


class ListBlock(CamelModel):
    type: Literal["list"] = "list"
    items: list[str]


class TableBlock(CamelModel):
    type: Literal["table"] = "table"
    columns: list[str]
    rows: list[list[str]]


class SourceBlock(CamelModel):
    type: Literal["source"] = "source"
    title: str = Field(min_length=1, max_length=200)
    url: str = Field(min_length=1, max_length=2000)
    snippet: str = Field(default="", max_length=500)


ChatBlock = Annotated[
    MarkdownBlock | CardBlock | ListBlock | TableBlock | SourceBlock,
    Field(discriminator="type"),
]


class DocContent(CamelModel):
    """Legacy multi-block document content kept for reading historical rows."""

    type: Literal["doc"] = "doc"
    blocks: list[ChatBlock]


class MarkdownResult(CamelModel):
    text: str


class TableResult(CamelModel):
    columns: list[str]
    rows: list[list[str]]


FormFieldType = Literal["text", "textarea", "select", "number", "cascade"]


class CascadeLevel(CamelModel):
    """One level of a ``cascade`` form field.

    ``key`` doubles as the ``params_schema`` property the picked value is
    submitted under, so a cascade path expands directly into skill params.
    ``options_from`` sources are resolved lazily by the client through
    ``POST /api/v1/form-options`` — never at form emit time, because each
    level's options depend on the ancestor selections made in the picker.
    """

    key: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=80)
    options: list[str] | None = None
    options_from: str | None = Field(default=None, max_length=64)


class FormField(CamelModel):
    key: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=80)
    type: FormFieldType = "text"
    required: bool = False
    options: list[str] | None = None
    options_from: str | None = Field(default=None, max_length=64)
    levels: list[CascadeLevel] | None = None

    @model_validator(mode="after")
    def _validate_cascade_levels(self) -> "FormField":
        if self.type == "cascade":
            if not self.levels or len(self.levels) < 2:
                raise ValueError("cascade field requires at least two levels")
            if self.options is not None or self.options_from is not None:
                raise ValueError("cascade field options live on its levels")
            keys = [level.key for level in self.levels]
            if len(set(keys)) != len(keys):
                raise ValueError("duplicate cascade level key")
        elif self.levels is not None:
            raise ValueError("levels are only allowed on cascade fields")
        return self


class FormResult(CamelModel):
    title: str | None = None
    submit_label: str | None = None
    fields: list[FormField] = Field(min_length=1)


class _AssistantContentBase(CamelModel):
    """Optional follow-up suggestion chips persisted with assistant content."""

    suggestions: list[str] | None = Field(default=None, max_length=10)


class MarkdownMessageContent(_AssistantContentBase):
    type: Literal["markdown"] = "markdown"
    result: MarkdownResult


class TableMessageContent(_AssistantContentBase):
    type: Literal["table"] = "table"
    result: TableResult


class FormMessageContent(_AssistantContentBase):
    type: Literal["form"] = "form"
    result: FormResult


class BlocksResult(CamelModel):
    blocks: list[ChatBlock] = Field(min_length=1, max_length=12)


class BlocksMessageContent(_AssistantContentBase):
    type: Literal["blocks"] = "blocks"
    result: BlocksResult


class TranslationJobRef(CamelModel):
    """Legacy read model: translation jobs were removed; historical rows only."""

    job_id: UUID
    file_name: str = Field(min_length=1, max_length=255)
    status: str = Field(min_length=1, max_length=32)


class TranslationJobsResult(CamelModel):
    jobs: list[TranslationJobRef] = Field(min_length=1)


class TranslationJobsMessageContent(CamelModel):
    type: Literal["translation_jobs"] = "translation_jobs"
    result: TranslationJobsResult


EnvelopeOutputType = Literal["markdown", "table", "form", "blocks"]
OUTPUT_TYPES: tuple[str, ...] = ("markdown", "table", "form", "blocks")

EnvelopeContent = Annotated[
    MarkdownMessageContent | TableMessageContent | FormMessageContent | BlocksMessageContent,
    Field(discriminator="type"),
]

MessageContent = Annotated[
    TextContent
    | MarkdownMessageContent
    | TableMessageContent
    | FormMessageContent
    | BlocksMessageContent
    | TranslationJobsMessageContent
    | DocContent,
    Field(discriminator="type"),
]


def _doc_blocks_to_text(blocks: list[ChatBlock]) -> str:
    parts: list[str] = []
    for block in blocks:
        if isinstance(block, MarkdownBlock):
            parts.append(block.text)
        elif isinstance(block, CardBlock):
            parts.append(f"## {block.title}\n{block.body}")
        elif isinstance(block, ListBlock):
            parts.append("\n".join(f"- {item}" for item in block.items))
        elif isinstance(block, SourceBlock):
            line = f"- [{block.title}]({block.url})"
            if block.snippet:
                line += f"：{block.snippet}"
            parts.append(line)
        else:
            header = "| " + " | ".join(block.columns) + " |"
            divider = "|" + "---|" * len(block.columns)
            body = ["| " + " | ".join(row) + " |" for row in block.rows]
            parts.append("\n".join([header, divider, *body]))
    return "\n\n".join(part for part in parts if part)


def _table_result_to_text(result: TableResult) -> str:
    header = "| " + " | ".join(result.columns) + " |"
    divider = "|" + "---|" * len(result.columns)
    body = ["| " + " | ".join(row) + " |" for row in result.rows]
    return "\n".join([header, divider, *body])


def _form_result_to_text(result: FormResult) -> str:
    lines: list[str] = []
    if result.title:
        lines.append(f"## {result.title}")
    for field in result.fields:
        hint = field.type if field.type != "text" else ""
        required = "（必填）" if field.required else ""
        options = f"（选项：{' / '.join(field.options or [])}）" if field.options else ""
        lines.append(f"- {field.label}{required}{options}{hint}")
    return "\n".join(lines)


def message_content_to_text(content: Mapping[str, object]) -> str:
    """Project persisted message content into plain text for prompts/replay."""
    content_type = content.get("type")
    if content_type == "text":
        return str(content["text"]) if "text" in content else ""
    if content_type == "markdown":
        result = content.get("result")
        if isinstance(result, Mapping):
            result_map = cast("Mapping[str, object]", result)
            text: object = result_map.get("text", "")
            return str(text)
        return ""
    if content_type == "table":
        try:
            return _table_result_to_text(TableResult.model_validate(content.get("result")))
        except ValidationError:
            return ""
    if content_type == "form":
        try:
            return _form_result_to_text(FormResult.model_validate(content.get("result")))
        except ValidationError:
            return ""
    if content_type == "blocks":
        try:
            blocks_content = BlocksMessageContent.model_validate(content)
        except ValidationError:
            return ""
        return _doc_blocks_to_text(blocks_content.result.blocks)
    if content_type == "doc":
        try:
            doc = DocContent.model_validate(content)
        except ValidationError:
            return ""
        return _doc_blocks_to_text(doc.blocks)
    if content_type == "translation_jobs":
        try:
            jobs_content = TranslationJobsMessageContent.model_validate(content)
        except ValidationError:
            return ""
        names = "、".join(job.file_name for job in jobs_content.result.jobs)
        return f"[文档翻译任务] {names}"
    return ""


def dump_message_content(content: CamelModel) -> dict[str, Any]:
    """Serialize a message content envelope, omitting unset ``suggestions``."""
    data = content.model_dump(mode="json", by_alias=True)
    if data.get("suggestions") is None:
        data.pop("suggestions", None)
    return data


def markdown_message_content(text: str) -> dict[str, Any]:
    """Normalize plain assistant text into the canonical markdown envelope."""
    content = MarkdownMessageContent.model_validate({"result": {"text": text}})
    return dump_message_content(content)


class CreatePersistedMessageRequest(CamelModel):
    client_message_id: UUID
    content: UserMessageContent


class PersistedMessageOut(CamelModel):
    id: UUID
    client_message_id: UUID
    conversation_id: UUID
    role: Literal["user", "assistant", "system", "tool"]
    content: MessageContent
    status: Literal["pending", "streaming", "completed", "cancelled", "failed"]
    created_at: datetime
    completed_at: datetime


class PersistedMessageData(CamelModel):
    user_message: PersistedMessageOut
    assistant_message: PersistedMessageOut


class PersistedMessagePage(CamelModel):
    items: list[PersistedMessageOut]
    next_cursor: str | None = None
