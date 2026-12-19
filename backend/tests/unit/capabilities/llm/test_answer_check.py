"""Unit tests for deterministic answer content checks."""

from app.capabilities.llm.answer_check import check_answer_content

MAX_LIST_ITEMS = 5
MAX_LINE_CHARS = 72


def test_check_markdown_clean() -> None:
    content = {"type": "markdown", "result": {"text": "- 一\n- 二\n- 三"}}
    assert (
        check_answer_content(content, max_list_items=MAX_LIST_ITEMS, max_line_chars=MAX_LINE_CHARS)
        == []
    )


def test_check_markdown_list_overflow() -> None:
    text = "\n".join(f"- item {i}" for i in range(6))
    content = {"type": "markdown", "result": {"text": text}}
    issues = check_answer_content(
        content, max_list_items=MAX_LIST_ITEMS, max_line_chars=MAX_LINE_CHARS
    )
    assert [i.code for i in issues] == ["list_overflow"]


def test_check_markdown_line_too_long() -> None:
    text = "- " + "长" * 80
    content = {"type": "markdown", "result": {"text": text}}
    issues = check_answer_content(
        content, max_list_items=MAX_LIST_ITEMS, max_line_chars=MAX_LINE_CHARS
    )
    assert [i.code for i in issues] == ["line_too_long"]


def test_check_markdown_empty_text() -> None:
    content = {"type": "markdown", "result": {"text": "   "}}
    issues = check_answer_content(
        content, max_list_items=MAX_LIST_ITEMS, max_line_chars=MAX_LINE_CHARS
    )
    assert [i.code for i in issues] == ["empty_text"]


def test_check_blocks_recurses_into_markdown_and_list() -> None:
    content = {
        "type": "blocks",
        "result": {
            "blocks": [
                {"type": "markdown", "text": "\n".join(f"- i{i}" for i in range(6))},
                {"type": "list", "items": ["a"] * 6},
                {"type": "card", "body": "- " + "x" * 80},
            ]
        },
    }
    issues = check_answer_content(
        content, max_list_items=MAX_LIST_ITEMS, max_line_chars=MAX_LINE_CHARS
    )
    codes = [i.code for i in issues]
    assert codes.count("list_overflow") == 2
    assert "line_too_long" in codes


def test_check_table_and_form_skipped() -> None:
    content = {
        "type": "table",
        "result": {"columns": ["a"], "rows": [["b"]]},
    }
    assert (
        check_answer_content(content, max_list_items=MAX_LIST_ITEMS, max_line_chars=MAX_LINE_CHARS)
        == []
    )
