"""Corpus candidate ranking: tokenization, BM25 scoring and selection.

Tokenization reuses one extractor for documents and queries: latin/kana
word tokens plus overlapping CJK bigrams (the same char-level strategy
used by CJK-aware BM25 baselines, since jieba-style segmenters do not
cover the mixed zh/ja corpus). Scoring is delegated to
``rank_bm25.BM25Okapi``; the index is cached on the immutable
``CorpusFile`` tuple so registry rescans rebuild it exactly once.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from functools import lru_cache
from itertools import pairwise
from typing import Any, cast

from rank_bm25 import BM25Okapi

from . import registry
from .registry import CorpusFile

# Lower rank value = preferred when relevance scores tie.
KIND_PRIORITY = {
    "textbook": 0,
    "guideline": 1,
    "drug-label": 2,
    "paper": 3,
    "surveillance": 4,
    "wiki": 5,
    "other": 6,
}

_WORD_RE = re.compile(r"[0-9A-Za-z぀-ヿ]{2,}|[一-鿿]{2,}")

_LANG_ALIASES = {
    "zh": "zh",
    "中文": "zh",
    "chinese": "zh",
    "ja": "ja",
    "jp": "ja",
    "日本語": "ja",
    "japanese": "ja",
    "en": "en",
    "英文": "en",
    "english": "en",
}


def normalize_lang(value: str) -> str | None:
    """Map user-facing language labels onto normalized ``zh|ja|en``."""
    key = value.strip().lower()
    if not key:
        return None
    return _LANG_ALIASES.get(key) or _LANG_ALIASES.get(value.strip())


def tokenize(text: str) -> tuple[str, ...]:
    """Search tokens with term frequency preserved.

    Word tokens (latin/kana runs, CJK runs of 2+) pass through once;
    CJK runs additionally emit every overlapping bigram so both
    languages are covered without a segmenter dependency.
    """
    tokens: list[str] = []
    lowered = text.lower()
    for match in _WORD_RE.finditer(lowered):
        token = match.group(0)
        tokens.append(token)
        if token.isascii() or any("぀" <= ch <= "ヿ" for ch in token):
            continue
        tokens.extend("".join(pair) for pair in pairwise(token))
    return tuple(tokens)


def query_terms(query: str) -> tuple[str, ...]:
    """Deduplicated, sorted query terms (excerpt hit positions)."""
    return tuple(sorted(set(tokenize(query))))


def _doc_text(item: CorpusFile) -> str:
    # Title is duplicated as a cheap field boost: BM25 has no field
    # weighting, so repeating the strongest signal approximates one.
    return f"{item.title} {item.title} {item.abs_path.name} {item.corpus_path}"


@lru_cache(maxsize=4)
def _bm25_index(files: tuple[CorpusFile, ...]) -> tuple[Any, tuple[str, ...]]:
    tokenized = [list(tokenize(_doc_text(item))) for item in files]
    paths = tuple(item.corpus_path for item in files)
    return BM25Okapi(tokenized), paths


def _bm25_scores(
    files: tuple[CorpusFile, ...], query: str
) -> dict[str, float]:
    """``corpus_path -> BM25 score`` for every indexed file."""
    if not files:
        return {}
    terms = list(query_terms(query))
    if not terms:
        return {path: 0.0 for path in (item.corpus_path for item in files)}
    bm25, paths = _bm25_index(files)
    # rank_bm25 ships no type stubs; get_scores returns a numpy array.
    raw = cast("Sequence[float]", bm25.get_scores(terms))
    return {path: float(score) for path, score in zip(paths, raw, strict=True)}


def select_documents(
    *,
    discipline: str = "",
    lang: str = "",
    kind: str = "",
    query: str = "",
    limit: int = 3,
) -> tuple[list[tuple[CorpusFile, float]], str | None]:
    """Rank corpus files for retrieval.

    Returns ``(scored_files, note)`` where scores are BM25 relevance
    values rounded for display; ``note`` explains an empty selection
    (unknown discipline / empty corpus / invalid lang) instead of
    silently returning ``[]``.
    """
    normalized_lang = normalize_lang(lang)
    if lang.strip() and normalized_lang is None:
        return [], f"无法识别的语言参数 {lang!r}（支持 zh/ja/en 或 中文/日本語/英文）"
    discipline = discipline.strip()
    kind = kind.strip()

    files = registry.iter_corpus_files()
    if discipline:
        known = {name for name, _ in registry.available_disciplines(normalized_lang)}
        if discipline not in known:
            return [], f"学科 {discipline!r} 在语料库中没有登记文件"

    scores = _bm25_scores(files, query)
    candidates: list[tuple[CorpusFile, float]] = []
    for item in files:
        if discipline and item.discipline != discipline:
            continue
        if normalized_lang and item.lang != normalized_lang:
            continue
        if kind and item.kind != kind:
            continue
        candidates.append((item, round(scores.get(item.corpus_path, 0.0), 1)))

    if not candidates:
        scope = discipline or "全部学科"
        return [], f"语料库中没有匹配的文件（学科={scope}）"

    candidates.sort(
        key=lambda pair: (
            -pair[1],
            KIND_PRIORITY.get(pair[0].kind, 9),
            pair[0].corpus_path,
        )
    )
    cap = max(1, min(limit, 20))
    return candidates[:cap], None
