"""Markdown assembly for corpus tool responses.

``render_discipline_listing`` emits metadata-only candidate lists;
``render_documents`` parses the selected winners through
``parsers.document_to_markdown`` (cached on file stat + budget) and joins
them into one markdown report. ``excerpt`` mode emits query-relevant
windows sized to fit the dispatcher note budget.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from . import ranking, registry
from .excerpt import (
    EXCERPT_PER_FILE_CHARS,
    EXCERPT_TOTAL_CHARS,
    PARSE_CHARS_PER_FILE,
    excerpt_markdown,
)
from .parsers import UnsupportedFormatError, document_to_markdown
from .registry import CorpusFile

logger = logging.getLogger(__name__)


@lru_cache(maxsize=64)
def _parse_cached(
    abs_path_str: str,
    mtime_ns: int,
    size: int,
    max_chars: int,
    max_pages: int,
    start_page: int,
) -> tuple[str, dict[str, object]]:
    return document_to_markdown(
        Path(abs_path_str),
        max_chars=max_chars,
        max_pages=max_pages,
        start_page=start_page,
    )


def parse_abs_path(
    abs_path: Path,
    *,
    max_chars: int,
    max_pages: int,
    start_page: int = 1,
) -> tuple[str, dict[str, object]]:
    """Parse one corpus file with stat-keyed caching (shared by all tools)."""
    stat = abs_path.stat()
    return _parse_cached(
        str(abs_path),
        stat.st_mtime_ns,
        stat.st_size,
        max_chars,
        max_pages,
        start_page,
    )


def parse_file(
    item: CorpusFile,
    *,
    max_chars: int,
    max_pages: int,
    start_page: int = 1,
) -> tuple[str, dict[str, object]]:
    return parse_abs_path(
        item.abs_path,
        max_chars=max_chars,
        max_pages=max_pages,
        start_page=start_page,
    )


def _try_parse(
    item: CorpusFile,
    *,
    max_chars: int,
    max_pages: int,
    start_page: int = 1,
) -> tuple[dict[str, object], str] | str:
    """Parse one file; returns ``(meta, markdown)`` or an error line."""
    try:
        markdown, meta = parse_file(
            item, max_chars=max_chars, max_pages=max_pages, start_page=start_page
        )
    except UnsupportedFormatError as exc:
        return str(exc)
    except Exception:
        logger.exception("corpus parse failed: %s", item.corpus_path)
        return f"{item.corpus_path}: 解析失败"
    return meta, markdown


def render_discipline_listing(
    *,
    discipline: str = "",
    lang: str = "",
    kind: str = "",
    query: str = "",
    limit: int = 50,
) -> str:
    """Markdown listing of candidate files (metadata only, no parsing)."""
    normalized_lang = ranking.normalize_lang(lang)
    lines = ["## 语料库文件清单", ""]
    if not discipline.strip():
        rows = registry.available_disciplines(normalized_lang)
        if not rows:
            lines.append("语料库为空或注册表不可用。")
            return "\n".join(lines)
        lines.append("| 学科 | 文件数 |")
        lines.append("| --- | ---: |")
        for name, count in rows:
            lines.append(f"| {name} | {count} |")
        lines.append("")
        lines.append("请指定 discipline 参数收敛到具体学科。")
        return "\n".join(lines)

    scored, note = ranking.select_documents(
        discipline=discipline,
        lang=lang,
        kind=kind,
        query=query,
        limit=limit,
    )
    if note:
        lines.append(note)
        return "\n".join(lines)
    for item, score in scored:
        lines.append(
            f"- **{item.title}** ({item.kind}/{item.lang}, 相关度 {score}) "
            f"— `{item.corpus_path}`"
        )
    return "\n".join(lines)


def document_header(item: CorpusFile, meta: dict[str, object]) -> str:
    header = (
        f"### {item.title}\n"
        f"- corpus_path: `{item.corpus_path}`\n"
        f"- discipline: {item.discipline} / lang: {item.lang} / kind: {item.kind}"
    )
    if str(meta.get("suffix", "")) == ".pdf":
        page_from = meta.get("page_from")
        page_to = meta.get("page_to")
        if page_from is not None and page_to is not None:
            header += f" / pages: {page_from}-{page_to}/{meta.get('total_pages')}"
        else:
            header += f" / pages: {meta.get('parsed_pages')}/{meta.get('total_pages')}"
    return header


def _error_section(errors: list[str]) -> str:
    return "## 解析跳过\n\n" + "\n".join(f"- {e}" for e in errors)


def render_documents(
    scored: list[tuple[CorpusFile, float]],
    *,
    max_chars: int,
    max_pages: int,
    excerpt: bool = False,
    query: str = "",
) -> str:
    """Parse selected files and join them into one markdown report.

    ``excerpt=True`` emits query-relevant windows instead of document heads,
    capped at ``EXCERPT_TOTAL_CHARS`` so the note fits the dispatcher budget.
    """
    sections: list[str] = []
    errors: list[str] = []

    if excerpt:
        terms = ranking.query_terms(query)
        excerpt_left = min(max_chars, EXCERPT_TOTAL_CHARS)
        for item, _rank in scored:
            if excerpt_left <= 0:
                break
            result = _try_parse(
                item, max_chars=PARSE_CHARS_PER_FILE, max_pages=max_pages
            )
            if isinstance(result, str):
                errors.append(result)
                continue
            meta, markdown = result
            body = excerpt_markdown(
                markdown, terms, max_chars=min(EXCERPT_PER_FILE_CHARS, excerpt_left)
            )
            excerpt_left -= len(body)
            sections.append(f"{document_header(item, meta)}\n\n{body}")
    else:
        budget_left = max_chars
        for item, _rank in scored:
            if budget_left <= 0:
                sections.append("…（总长度预算已用完，未解析后续文件）")
                break
            result = _try_parse(item, max_chars=budget_left, max_pages=max_pages)
            if isinstance(result, str):
                errors.append(result)
                continue
            meta, markdown = result
            sections.append(f"{document_header(item, meta)}\n\n{markdown}")
            budget_left -= len(markdown)

    if errors:
        sections.append(_error_section(errors))
    if not sections:
        return "语料库文件解析后无可用内容。"
    return "\n\n---\n\n".join(sections)
