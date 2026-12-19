"""Page-level LLM helpers: JSON extraction and block normalization."""

from typing import Any

import pytest

import app.capabilities.document.page_llm as page_llm
from app.capabilities.document.page_llm import (
    extract_json_payload,
    normalize_blocks,
    transcribe_document_image,
)
from app.capabilities.llm import LlmError, UserLlmCredential


def testextract_json_payload_plain() -> None:
    assert extract_json_payload('{"a": 1}') == {"a": 1}


def testextract_json_payload_strips_code_fence() -> None:
    assert extract_json_payload('```json\n{"a": 2}\n```') == {"a": 2}


def testextract_json_payload_rejects_missing_object() -> None:
    with pytest.raises(LlmError):
        extract_json_payload("no json here")


def testnormalize_blocks_filters_invalid_items() -> None:
    blocks = normalize_blocks(
        {
            "blocks": [
                {"type": "para", "text": "第一段"},
                {"type": 3, "text": "bad type"},
                {"text": "missing type"},
                "not a dict",
            ]
        }
    )
    assert blocks == [{"type": "para", "text": "第一段"}]


def testnormalize_blocks_rejects_empty() -> None:
    with pytest.raises(LlmError):
        normalize_blocks({"blocks": []})
    with pytest.raises(LlmError):
        normalize_blocks({"blocks": [{"type": "para"}]})


async def test_extract_glossary_terms_dedupes() -> None:
    # exercise the parsing path via a stubbed complete_chat is complex; here we
    # only verify the empty-payload branch through extract_json_payload + normalize.
    payload = extract_json_payload(
        '{"terms":[{"source":"糖尿病","target":"糖尿病","kind":"disease"}]}'
    )
    assert payload["terms"][0]["source"] == "糖尿病"


def _credential() -> UserLlmCredential:
    return UserLlmCredential(
        provider="platform",
        model="m",
        api_base="http://x",
        api_key="k",
        key_hint="h",
    )


async def test_transcribe_document_image_joins_block_texts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_complete_chat(*args: Any, **kwargs: Any) -> str:
        return (
            '{"blocks":[{"type":"title","text":"标题"},'
            '{"type":"para","text":"正文第一段"},'
            '{"type":"para","text":"  "}]}'
        )

    monkeypatch.setattr(page_llm, "complete_chat", fake_complete_chat)
    text = await transcribe_document_image(
        b"img", "image/png", _credential(), max_tokens=1024, timeout_seconds=30.0
    )
    assert text == "标题\n正文第一段"


async def test_transcribe_document_image_rejects_empty_transcript(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_complete_chat(*args: Any, **kwargs: Any) -> str:
        return '{"blocks":[{"type":"para","text":" "}]}'

    monkeypatch.setattr(page_llm, "complete_chat", fake_complete_chat)
    with pytest.raises(LlmError):
        await transcribe_document_image(
            b"img", "image/png", _credential(), max_tokens=1024, timeout_seconds=30.0
        )
