"""Query-relevance excerpt extraction from parsed markdown.

Pure string transformation: hit positions from ``ranking.query_terms``
expand to ``±window`` char windows that are merged and emitted in
document order until the per-file budget is spent. Documents without
hits fall back to their head. Hit scanning is delegated to the ``re``
engine; this module only orchestrates window merging and budgeting.
"""

from __future__ import annotations

import re
from itertools import islice

# Excerpt-mode budgets: total note stays under the dispatcher per-note cap
# (tool_note_max_chars=3000) so no global config change is needed.
EXCERPT_TOTAL_CHARS = 2400
EXCERPT_PER_FILE_CHARS = 800
EXCERPT_WINDOW = 250
EXCERPT_FALLBACK_CHARS = 500
PARSE_CHARS_PER_FILE = 24000

# Hit collection caps: per-term quota keeps one frequent term from starving
# the windows of every later term; the total cap bounds worst-case work.
MAX_HITS_PER_TERM = 50
MAX_HITS_TOTAL = 500

_Hit = tuple[int, int]


def _term_hits(lowered_text: str, term: str) -> list[_Hit]:
    """Non-overlapping ``(start, end)`` spans for one literal term."""
    return [
        (match.start(), match.end())
        for match in islice(
            re.finditer(re.escape(term), lowered_text), MAX_HITS_PER_TERM
        )
    ]


def _collect_hits(lowered_text: str, terms: tuple[str, ...]) -> list[_Hit]:
    """Merged, sorted hit spans across all terms within both quotas."""
    hits = [
        span
        for term in terms
        if (cleaned := term.strip().lower())
        for span in _term_hits(lowered_text, cleaned)
    ]
    return sorted(hits)[:MAX_HITS_TOTAL]


def _merge_windows(hits: list[_Hit], text_len: int, window: int) -> list[_Hit]:
    """Expand hits to ``±window`` spans and merge overlapping ones."""
    windows: list[list[int]] = []
    for start, end in hits:
        lo = max(0, start - window)
        hi = min(text_len, end + window)
        if windows and lo <= windows[-1][1]:
            windows[-1][1] = max(windows[-1][1], hi)
        else:
            windows.append([lo, hi])
    return [(lo, hi) for lo, hi in windows]


def _emit_windows(
    markdown: str,
    windows: list[_Hit],
    *,
    max_chars: int,
    fallback_chars: int,
) -> str:
    """Join window segments in document order until ``max_chars`` is spent."""
    parts: list[str] = []
    used = 0
    for lo, hi in windows:
        segment = markdown[lo:hi].strip()
        if not segment:
            continue
        if used + len(segment) > max_chars:
            remaining = max_chars - used
            if remaining > 40:
                parts.append(segment[:remaining] + "…")
            break
        parts.append(segment)
        used += len(segment)
        if used >= max_chars:
            break
    if not parts:
        return markdown[:fallback_chars]
    return "\n\n…\n\n".join(parts) + "\n\n…（相关度摘录，非全文）"


def excerpt_markdown(
    markdown: str,
    terms: tuple[str, ...],
    *,
    window: int = EXCERPT_WINDOW,
    max_chars: int = EXCERPT_PER_FILE_CHARS,
    fallback_chars: int = EXCERPT_FALLBACK_CHARS,
) -> str:
    """Extract query-relevant windows from a full markdown document.

    Each term contributes at most ``MAX_HITS_PER_TERM`` hit positions
    (capped globally at ``MAX_HITS_TOTAL``); windows are merged in document
    order until ``max_chars`` is spent. Documents without hits fall back to
    their head.
    """
    if max_chars <= 0 or not markdown:
        return ""
    hits = _collect_hits(markdown.lower(), terms)
    if not hits:
        head = markdown[:fallback_chars]
        suffix = "\n\n…（相关度摘录：无关键词命中，取文件开头）"
        return head + (suffix if len(markdown) > fallback_chars else "")
    windows = _merge_windows(hits, len(markdown), window)
    return _emit_windows(
        markdown, windows, max_chars=max_chars, fallback_chars=fallback_chars
    )
