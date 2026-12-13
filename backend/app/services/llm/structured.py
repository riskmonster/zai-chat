"""Structured output helpers for skill-declared ``output_format``.

Skills may declare ``output_format: envelope`` in prompt front-matter. The
model is then constrained to emit a single JSON object matching the render
envelope (``{"type": "markdown"|"table"|"form", "result": {...}}``) defined in
``app.schemas.message``. This module owns the prompt instruction, the litellm
``response_format`` passthrough value, final validation of the accumulated
stream text, and the plain-text → markdown normalization used for every
assistant response.
"""

import json
import logging
from functools import lru_cache
from typing import Any, cast

from pydantic import TypeAdapter, ValidationError

from app.schemas.message import EnvelopeContent, markdown_message_content

__all__ = [
    "ENVELOPE_OUTPUT_FORMAT",
    "ENVELOPE_RESPONSE_FORMAT",
    "envelope_output_instruction",
    "envelope_output_schema",
    "markdown_message_content",
    "parse_envelope_content",
]

logger = logging.getLogger(__name__)

ENVELOPE_OUTPUT_FORMAT = "envelope"
ENVELOPE_RESPONSE_FORMAT: dict[str, Any] = {"type": "json_object"}

_ENVELOPE_ADAPTER: TypeAdapter[EnvelopeContent] = TypeAdapter(EnvelopeContent)


@lru_cache(maxsize=1)
def envelope_output_schema() -> dict[str, Any]:
    return _ENVELOPE_ADAPTER.json_schema()


@lru_cache(maxsize=1)
def envelope_output_instruction() -> str:
    schema = json.dumps(envelope_output_schema(), ensure_ascii=False)
    return (
        "【输出格式要求】本次回复必须且只能是一个 JSON 对象，形如 "
        '{"type":"<渲染类型>","result":{...}}，type 仅限以下三种：\n'
        '- {"type":"markdown","result":{"text":"<markdown 文本>"}}：'
        "普通问答、解释、建议等富文本回复一律使用此类型。\n"
        '- {"type":"table","result":{"columns":["<列名>",...],'
        '"rows":[["<单元格>",...],...]}}：仅当数据适合表格对比时使用。\n'
        '- {"type":"form","result":{"title":"<可选标题>","submitLabel":"<可选提交按钮文案>",'
        '"fields":[{"key":"<字段键>","label":"<显示名>","type":"text|textarea|select|number",'
        '"required":true|false,"options":["<选项>",...]}]}}：'
        "仅当需要收集用户结构化输入时使用；select 类型必须给出 options。\n"
        "除该 JSON 对象外不要输出任何其他字符。内容结构 Schema：\n" + schema
    )


def parse_envelope_content(text: str) -> dict[str, Any] | None:
    """Validate accumulated model output into persisted envelope content.

    Returns ``None`` when the text is not a valid envelope payload; callers
    fall back to wrapping the raw text as a markdown message.
    """
    stripped = text.strip()
    if not stripped:
        return None
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        stripped = "\n".join(lines).strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        logger.info("structured output is not valid JSON, falling back to markdown")
        return None
    if not isinstance(parsed, dict):
        return None
    payload = cast("dict[str, Any]", parsed)
    try:
        content = _ENVELOPE_ADAPTER.validate_python(payload)
    except ValidationError:
        logger.info("structured output failed schema validation, falling back to markdown")
        return None
    return content.model_dump(mode="json", by_alias=True)
