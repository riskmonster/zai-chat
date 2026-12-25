"""Chunking: parent-path aware passages over parsed page blocks.

Ported from ``docs/textbooks/japan/tools/med-rag`` chunker semantics: chunks
follow the document's heading skeleton (章-节-目), each chunk carries its
parent path so retrieval can cite ``book > chapter > section`` plus page.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

DEFAULT_CHUNK_CHARS = 1200
MIN_CHUNK_CHARS = 120

# Markdown ATX headings and common CJK chapter markers.
_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_CJK_HEADING_RE = re.compile(
    r"^\s*(第[0-9０-９一二三四五六七八九十百千]+[章节部编巻卷回]\s*\S.*"
    r"|[0-9０-９]+[\.、]\s*\S.*)$"
)


@dataclass(frozen=True, slots=True)
class PageBlock:
    page_no: int | None
    text: str


@dataclass(slots=True)
class ChunkDraft:
    content: str
    page_no: int | None
    parent_path: str
    chunk_kind: str = "paragraph"
    meta: dict[str, object] = field(default_factory=dict)


@dataclass(slots=True)
class _Section:
    heading: str
    lines: list[str] = field(default_factory=list)
    page_no: int | None = None


def _heading_level_and_text(line: str) -> tuple[int, str] | None:
    md = _MD_HEADING_RE.match(line)
    if md:
        return len(md.group(1)), md.group(2).strip()
    if _CJK_HEADING_RE.match(line):
        return 2, line.strip()
    return None


def _split_sections(blocks: list[PageBlock]) -> list[_Section]:
    """Group lines under the nearest heading; preamble goes to a root section."""
    sections: list[_Section] = [_Section(heading="")]
    for block in blocks:
        for raw in block.text.splitlines():
            line = raw.strip()
            if not line:
                continue
            heading = _heading_level_and_text(line)
            if heading is not None:
                sections.append(_Section(heading=heading[1], page_no=block.page_no))
            else:
                sections[-1].lines.append(line)
                if sections[-1].page_no is None:
                    sections[-1].page_no = block.page_no
    return sections


def _pack_section(section: _Section, chunk_chars: int) -> list[ChunkDraft]:
    text = "\n".join(section.lines).strip()
    if not text:
        return []
    if len(text) <= chunk_chars:
        return [
            ChunkDraft(
                content=text,
                page_no=section.page_no,
                parent_path=section.heading,
            )
        ]
    chunks: list[ChunkDraft] = []
    buf: list[str] = []
    size = 0
    for line in section.lines:
        line_len = len(line) + 1
        if size + line_len > chunk_chars and buf and size >= MIN_CHUNK_CHARS:
            chunks.append(
                ChunkDraft(
                    content="\n".join(buf).strip(),
                    page_no=section.page_no,
                    parent_path=section.heading,
                )
            )
            buf, size = [], 0
        buf.append(line)
        size += line_len
    if buf:
        chunks.append(
            ChunkDraft(
                content="\n".join(buf).strip(),
                page_no=section.page_no,
                parent_path=section.heading,
            )
        )
    return chunks


def chunk_blocks(
    blocks: list[PageBlock],
    *,
    chunk_chars: int = DEFAULT_CHUNK_CHARS,
    meta: dict[str, object] | None = None,
) -> list[ChunkDraft]:
    """Chunk parsed page blocks into retrieval units with parent paths."""
    shared_meta = meta or {}
    chunks: list[ChunkDraft] = []
    for section in _split_sections(blocks):
        for draft in _pack_section(section, chunk_chars):
            draft.meta.update(shared_meta)
            chunks.append(draft)
    return [c for c in chunks if len(c.content) >= MIN_CHUNK_CHARS or c.parent_path]
