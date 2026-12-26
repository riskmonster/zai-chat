"""Render translated page blocks into the downloadable docx artifact."""

from typing import Any

from app.capabilities.document.markdown_docx import render_markdown_docx

_BLOCK_HEAD = "## "


def _block_markdown(block: dict[str, Any]) -> str:
    block_type = str(block.get("type", "para"))
    text = str(block.get("text", "")).strip()
    if not text:
        return ""
    if block_type == "title":
        return f"{_BLOCK_HEAD}{text}"
    if block_type == "caption":
        return f"*{text}*"
    if block_type == "header" or block_type == "footer":
        return f"_{text}_"
    return text


def blocks_to_markdown(
    pages: list[tuple[int, list[dict[str, Any]]]],
) -> str:
    """Join per-page translated blocks into one markdown document."""
    sections: list[str] = []
    for page_no, blocks in pages:
        lines = [
            line
            for block in blocks
            for line in [_block_markdown(block)]
            if line
        ]
        if not lines:
            continue
        sections.append(f"{_BLOCK_HEAD}第 {page_no} 页\n\n" + "\n\n".join(lines))
    return "\n\n".join(sections)


def render_translated_docx(
    pages: list[tuple[int, list[dict[str, Any]]]],
) -> bytes:
    return render_markdown_docx(blocks_to_markdown(pages))
