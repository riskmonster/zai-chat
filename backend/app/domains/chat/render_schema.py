"""Standalone render-envelope JSON Schema derived from the Pydantic union.

The assistant message content union in
``app.domains.chat.schemas.message.MessageContent`` is the runtime validator.
Exporting its schema keeps ``docs/api/render-envelope.schema.json`` — the
contract the WeChat client validates against — in lockstep with the backend.
"""

from typing import Any

from pydantic import TypeAdapter

from app.domains.chat.schemas.message import MessageContent

SCHEMA_ID = "https://zai-chat-mp.local/schemas/render-envelope.schema.json"
SCHEMA_DRAFT = "https://json-schema.org/draft/2020-12/schema"


def render_envelope_schema() -> dict[str, Any]:
    schema = TypeAdapter(MessageContent).json_schema(by_alias=True)
    return {
        "$schema": SCHEMA_DRAFT,
        "$id": SCHEMA_ID,
        **schema,
    }
