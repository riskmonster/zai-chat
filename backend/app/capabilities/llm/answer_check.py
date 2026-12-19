"""Deterministic post-generation answer checks (measurement mode).

Validates the persisted ``{type, result}`` envelope content against the
output conventions declared by skill prompts (e.g. chat: ≤5 list items,
≤72 chars per line). Issues are logged for observability; they never block
or mutate the answer in this phase.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast

_LIST_ITEM_PATTERN = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")


@dataclass(frozen=True, slots=True)
class AnswerIssue:
    code: str
    detail: str


def check_markdown_text(
    text: str,
    *,
    max_list_items: int,
    max_line_chars: int,
) -> list[AnswerIssue]:
    issues: list[AnswerIssue] = []
    if not text.strip():
        return [AnswerIssue(code="empty_text", detail="markdown text is blank")]
    list_items = 0
    for line in text.splitlines():
        if _LIST_ITEM_PATTERN.match(line):
            list_items += 1
            content = _LIST_ITEM_PATTERN.sub("", line).strip()
            if len(content) > max_line_chars:
                issues.append(
                    AnswerIssue(
                        code="line_too_long",
                        detail=f"list line has {len(content)} chars (> {max_line_chars})",
                    )
                )
    if list_items > max_list_items:
        issues.append(
            AnswerIssue(
                code="list_overflow",
                detail=f"{list_items} list items (> {max_list_items})",
            )
        )
    return issues


def _check_markdown(
    text: str,
    *,
    max_list_items: int,
    max_line_chars: int,
    path: str | None = None,
) -> list[AnswerIssue]:
    issues = check_markdown_text(
        text,
        max_list_items=max_list_items,
        max_line_chars=max_line_chars,
    )
    if path is None:
        return issues
    return [AnswerIssue(code=i.code, detail=f"{path}: {i.detail}") for i in issues]


def _check_block(
    block: Mapping[str, Any],
    *,
    max_list_items: int,
    max_line_chars: int,
    path: str,
) -> list[AnswerIssue]:
    block_type = block.get("type")
    issues: list[AnswerIssue] = []
    if block_type == "markdown":
        text = block.get("text")
        if isinstance(text, str):
            issues.extend(
                _check_markdown(
                    text,
                    max_list_items=max_list_items,
                    max_line_chars=max_line_chars,
                    path=path,
                )
            )
    elif block_type == "card":
        body = block.get("body")
        if isinstance(body, str):
            issues.extend(
                _check_markdown(
                    body,
                    max_list_items=max_list_items,
                    max_line_chars=max_line_chars,
                    path=path,
                )
            )
    elif block_type == "list":
        items = block.get("items")
        if isinstance(items, list):
            item_list = cast("list[object]", items)
            if len(item_list) > max_list_items:
                issues.append(
                    AnswerIssue(
                        code="list_overflow",
                        detail=f"{path}: {len(item_list)} items (> {max_list_items})",
                    )
                )
    return issues


def check_answer_content(
    content: Mapping[str, Any],
    *,
    max_list_items: int,
    max_line_chars: int,
) -> list[AnswerIssue]:
    """Validate persisted envelope content; returns issues (never raises)."""
    content_type = content.get("type")
    result = content.get("result")
    if not isinstance(result, Mapping):
        return []
    result_map = cast("Mapping[str, Any]", result)

    if content_type == "markdown":
        text = result_map.get("text")
        if isinstance(text, str):
            return _check_markdown(
                text,
                max_list_items=max_list_items,
                max_line_chars=max_line_chars,
            )
        return []
    if content_type == "blocks":
        blocks = result_map.get("blocks")
        if not isinstance(blocks, list):
            return []
        issues: list[AnswerIssue] = []
        for index, block in enumerate(cast("list[object]", blocks)):
            if isinstance(block, Mapping):
                issues.extend(
                    _check_block(
                        cast("Mapping[str, Any]", block),
                        max_list_items=max_list_items,
                        max_line_chars=max_line_chars,
                        path=f"blocks[{index}]",
                    )
                )
        return issues
    # table/form/doc/text are schema-constrained or legacy; nothing to check.
    return []
