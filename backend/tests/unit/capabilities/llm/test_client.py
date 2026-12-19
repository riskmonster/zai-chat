"""LLM client message conversion: text-only and multimodal (image) parts."""

import base64
from typing import Any, cast

from app.capabilities.llm.client import (
    LlmChatMessage,
    LlmImageData,
    litellm_messages,
)


def test_text_only_messages_stay_strings() -> None:
    messages = [
        LlmChatMessage(role="system", content="你是助手"),
        LlmChatMessage(role="user", content="你好"),
    ]
    converted = litellm_messages(messages)
    assert converted == [
        {"role": "system", "content": "你是助手"},
        {"role": "user", "content": "你好"},
    ]


def test_image_message_emits_openai_parts() -> None:
    payload = b"\x89PNG fake bytes"
    messages = [
        LlmChatMessage(
            role="user",
            content="请转录这一页",
            images=(LlmImageData(data=payload, media_type="image/png"),),
        )
    ]
    converted = litellm_messages(messages)
    content = converted[0]["content"]
    assert isinstance(content, list)
    parts = cast("list[dict[str, Any]]", content)
    assert parts[0] == {"type": "text", "text": "请转录这一页"}
    image_part = parts[1]
    assert image_part["type"] == "image_url"
    expected = "data:image/png;base64," + base64.b64encode(payload).decode("ascii")
    assert image_part["image_url"]["url"] == expected


def test_image_only_message_skips_empty_text() -> None:
    messages = [
        LlmChatMessage(
            role="user",
            content="",
            images=(LlmImageData(data=b"img"),),
        )
    ]
    content = litellm_messages(messages)[0]["content"]
    assert isinstance(content, list)
    parts = cast("list[dict[str, Any]]", content)
    assert len(parts) == 1
    assert parts[0]["type"] == "image_url"
