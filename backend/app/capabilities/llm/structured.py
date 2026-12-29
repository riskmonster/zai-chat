"""Structured output helpers for skill-declared ``output_types``.

Skills may declare ``output_types`` in prompt front-matter to restrict which
envelope types the model may emit (``markdown``/``table``/``form``/``blocks``).
The model is constrained to emit a single JSON object matching the render
envelope defined in ``app.domains.chat.schemas.message``. This module owns the prompt
instruction, the litellm ``response_format`` passthrough value, final
validation of the accumulated stream text, and the plain-text → markdown
normalization used for every assistant response.
"""

import json
import logging
from collections.abc import Mapping, Sequence
from functools import lru_cache
from typing import Any, cast

from pydantic import BaseModel, TypeAdapter, ValidationError

from app.capabilities.llm.envelope_stream import EnvelopeDeltaExtractor
from app.domains.chat.schemas.message import (
    OUTPUT_TYPES,
    BlocksMessageContent,
    EnvelopeContent,
    FormMessageContent,
    MarkdownMessageContent,
    TableMessageContent,
    dump_message_content,
    markdown_message_content,
)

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

_OUTPUT_MODELS: dict[str, type[BaseModel]] = {
    "markdown": MarkdownMessageContent,
    "table": TableMessageContent,
    "form": FormMessageContent,
    "blocks": BlocksMessageContent,
}

_TYPE_HINTS: dict[str, str] = {
    "markdown": (
        '- {"type":"markdown","result":{"text":"<markdown 文本>"}}：'
        "普通问答、解释、建议等富文本回复一律使用此类型。"
    ),
    "table": (
        '- {"type":"table","result":{"columns":["<列名>",...],'
        '"rows":[["<单元格>",...],...]}}：仅当数据适合表格对比时使用。'
    ),
    "form": (
        '- {"type":"form","result":{"title":"<可选标题>","submitLabel":"<可选提交按钮文案>",'
        '"fields":[{"key":"<字段键>","label":"<显示名>","type":"text|textarea|select|number",'
        '"required":true|false,"options":["<选项>",...]}]}}：'
        "仅当需要收集用户结构化输入时使用；select 类型必须给出 options。"
    ),
    "blocks": (
        '- {"type":"blocks","result":{"blocks":[<区块>,...]}}：'
        "当回复由异构区块混排时使用（如开场白+卡片+列表）。区块类型："
        '{"type":"markdown","text":"<markdown>"}、'
        '{"type":"card","title":"<标题>","body":"<markdown>"}、'
        '{"type":"list","items":["<条目>",...]}、'
        '{"type":"table","columns":[...],"rows":[[...],...]}、'
        '{"type":"source","title":"<标题>","url":"<链接>","snippet":"<可选摘要>"}；'
        "建议首块用 markdown 承载开场白，自由文本优先用 markdown 区块。"
    ),
}


def _normalized_output_types(output_types: Sequence[str] | None) -> tuple[str, ...]:
    if not output_types:
        return OUTPUT_TYPES
    names = tuple(sorted(set(output_types)))
    unknown = [name for name in names if name not in _OUTPUT_MODELS]
    if unknown:
        raise ValueError(f"unknown output_types: {unknown}")
    return names


@lru_cache(maxsize=8)
def _schema_for(types_key: tuple[str, ...]) -> dict[str, Any]:
    return {
        "anyOf": [_OUTPUT_MODELS[name].model_json_schema() for name in types_key],
    }


@lru_cache(maxsize=1)
def envelope_output_schema() -> dict[str, Any]:
    return _ENVELOPE_ADAPTER.json_schema()


@lru_cache(maxsize=8)
def _envelope_instruction_cached(types_key: tuple[str, ...]) -> str:
    schema = json.dumps(_schema_for(types_key), ensure_ascii=False)
    lines = [
        "【输出格式要求】本次回复必须且只能是一个 JSON 对象，形如 "
        '{"type":"<渲染类型>","result":{...}}，type 仅限以下几种：'
    ]
    lines.extend(_TYPE_HINTS[name] for name in types_key)
    lines.append("除该 JSON 对象外不要输出任何其他字符。内容结构 Schema：\n" + schema)
    return "\n".join(lines)


def envelope_output_instruction(output_types: Sequence[str] | None = None) -> str:
    return _envelope_instruction_cached(_normalized_output_types(output_types))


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
        return _lenient_envelope_text(stripped)
    if not isinstance(parsed, dict):
        return None
    payload = cast("dict[str, Any]", parsed)
    try:
        content = _ENVELOPE_ADAPTER.validate_python(payload)
    except ValidationError:
        logger.info("structured output failed schema validation, falling back to markdown")
        return _result_text_content(payload) or _lenient_envelope_text(stripped)
    return dump_message_content(content)


def _result_text_content(payload: Mapping[str, Any]) -> dict[str, Any] | None:
    """Rescue ``result.text`` when the envelope ``type`` drifted from the contract.

    Models occasionally echo the ``response_format`` name (``json_object``) or
    omit/rename ``type``; the payload is still a usable markdown answer, so we
    persist it as a markdown envelope instead of leaking raw JSON to clients.
    """
    result = payload.get("result")
    if isinstance(result, Mapping):
        text = cast("Mapping[str, Any]", result).get("text")
        if isinstance(text, str) and text.strip():
            return markdown_message_content(text)
    return None


def _lenient_envelope_text(text: str) -> dict[str, Any] | None:
    """Best-effort display-text extraction for malformed/truncated envelopes."""
    if not text.startswith("{"):
        return None
    display_text = EnvelopeDeltaExtractor().feed(text)
    if display_text.strip():
        return markdown_message_content(display_text)
    return None
