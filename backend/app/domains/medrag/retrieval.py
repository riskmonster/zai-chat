"""BM25 retrieval over rag_chunks with CJK bigram + latin tokenization.

Zero-dependency port of ``tools/med-rag`` retriever semantics. The index is
built lazily from the database and cached in-process; ``corpus_fingerprint``
invalidates it whenever documents are re-ingested.
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.medrag import RagChunk, RagDocument

logger = logging.getLogger(__name__)

_WORD_RE = re.compile(r"[a-zA-Z0-9]+")
_CJK_RE = re.compile(r"[぀-ヿ㐀-鿿豈-﫿가-힯]")

BM25_K1 = 1.5
BM25_B = 0.75

DEFAULT_TOP_K = 8
MIN_SCORE = 1.0

# Auto title anchoring: a book_title matches the query when enough of its
# tokens appear in the query — either majority coverage (short titles) or an
# absolute shared-token count (long guideline/series titles).
ANCHOR_MIN_SHARED = 2
ANCHOR_MIN_COVERAGE = 0.5
ANCHOR_MIN_SHARED_STRONG = 4
ANCHOR_SINGLE_TOKEN_MIN_LEN = 3

_NORM_RE = re.compile(r"[^\w぀-ヿ㐀-鿿豈-﫿가-힯]+")


def _norm_text(text: str) -> str:
    """Casefold and strip everything except word chars and CJK/kana."""
    return _NORM_RE.sub("", (text or "").casefold())


def tokenize(text: str) -> list[str]:
    """Latin words + CJK char bigrams (covers zh/ja mixed text)."""
    lowered = (text or "").lower()
    tokens = _WORD_RE.findall(lowered)
    # Collapse consecutive CJK chars into runs, then bigram each run.
    run: list[str] = []
    for char in lowered:
        if _CJK_RE.match(char):
            run.append(char)
        else:
            tokens.extend(_bigrams("".join(run)))
            run = []
    tokens.extend(_bigrams("".join(run)))
    return tokens


def _bigrams(text: str) -> list[str]:
    if len(text) < 2:
        return [text] if text else []
    return [text[i : i + 2] for i in range(len(text) - 1)]


@dataclass(frozen=True, slots=True)
class ChunkRecord:
    id: str
    document_id: str
    book_title: str
    discipline: str
    lang: str
    kind: str
    parent_path: str
    page_no: int | None
    content: str
    semester: int | None = None
    course: str | None = None

    def citation(self) -> str:
        page = f"P{self.page_no}" if self.page_no else ""
        path = f" > {self.parent_path}" if self.parent_path else ""
        return f"《{self.book_title}》{path} {page}".strip()


@dataclass(frozen=True, slots=True)
class ScoredChunk:
    chunk: ChunkRecord
    score: float


class _BM25Index:
    def __init__(self, records: list[ChunkRecord]) -> None:
        self._records = records
        self._doc_tokens: list[list[str]] = []
        self._doc_len: list[int] = []
        self._norm_titles: list[str] = []
        self._title_profiles: list[tuple[str, str, frozenset[str]]] = []
        self._generic_title_tokens: set[str] = set()
        self._df: dict[str, int] = {}
        self._avg_len = 0.0
        self._build()

    def _build(self) -> None:
        seen_titles: set[str] = set()
        for record in self._records:
            tokens = tokenize(record.content)
            self._doc_tokens.append(tokens)
            self._doc_len.append(len(tokens))
            for term in set(tokens):
                self._df[term] = self._df.get(term, 0) + 1
            norm_title = _norm_text(record.book_title)
            self._norm_titles.append(norm_title)
            if norm_title and norm_title not in seen_titles:
                seen_titles.add(norm_title)
                self._title_profiles.append(
                    (record.book_title, norm_title, frozenset(tokenize(record.book_title)))
                )
        total = sum(self._doc_len)
        self._avg_len = total / len(self._doc_len) if self._doc_len else 0.0
        self._n = len(self._records)
        title_df: dict[str, int] = {}
        for _raw, _norm, title_tokens in self._title_profiles:
            for token in title_tokens:
                title_df[token] = title_df.get(token, 0) + 1
        generic_threshold = max(3, int(len(self._title_profiles) * 0.02))
        self._generic_title_tokens = {
            token for token, count in title_df.items() if count > generic_threshold
        }

    def detect_anchors(self, query: str) -> list[str]:
        """Return raw ``book_title`` values mentioned in ``query``.

        Matching is token based over *meaningful* title tokens — tokens that
        appear in a large share of titles (``ガイドライン``, ``医学``, …) are
        treated as generic and cannot anchor on their own. A title matches
        when enough of its meaningful tokens appear in the query: either
        majority coverage (short titles) or an absolute shared count (long
        guideline/series titles).
        """
        query_tokens = frozenset(tokenize(query))
        if not query_tokens:
            return []
        anchors: list[str] = []
        for raw_title, _norm, title_tokens in self._title_profiles:
            meaningful = title_tokens - self._generic_title_tokens
            if not meaningful:
                continue
            shared = meaningful & query_tokens
            count = len(shared)
            matched = count >= ANCHOR_MIN_SHARED and (
                count / len(meaningful) >= ANCHOR_MIN_COVERAGE
                or count >= ANCHOR_MIN_SHARED_STRONG
            )
            if not matched and len(meaningful) == 1:
                token = next(iter(meaningful))
                matched = (
                    token in query_tokens
                    and len(token) >= ANCHOR_SINGLE_TOKEN_MIN_LEN
                )
            if matched:
                anchors.append(raw_title)
        return anchors

    def search(
        self,
        query_tokens: list[str],
        *,
        top_k: int,
        discipline: str | None = None,
        lang: str | None = None,
        kind: str | None = None,
        title: str | None = None,
        title_set: frozenset[str] | None = None,
    ) -> list[ScoredChunk]:
        if not query_tokens or not self._records:
            return []
        title_norm = _norm_text(title) if title else ""
        query_terms = {term: query_tokens.count(term) for term in set(query_tokens)}
        scored: list[ScoredChunk] = []
        for index, tokens in enumerate(self._doc_tokens):
            record = self._records[index]
            if discipline and record.discipline != discipline:
                continue
            if lang and record.lang != lang:
                continue
            if kind and record.kind != kind:
                continue
            if title_norm and title_norm not in self._norm_titles[index]:
                continue
            if title_set is not None and self._norm_titles[index] not in title_set:
                continue
            tf: dict[str, int] = {}
            for token in tokens:
                tf[token] = tf.get(token, 0) + 1
            score = 0.0
            doc_len = self._doc_len[index] or 1
            for term, qfreq in query_terms.items():
                freq = tf.get(term)
                if not freq:
                    continue
                df = self._df.get(term, 0)
                idf = math.log(1 + (self._n - df + 0.5) / (df + 0.5))
                denom = freq + BM25_K1 * (
                    1 - BM25_B + BM25_B * doc_len / (self._avg_len or 1)
                )
                score += idf * (freq * (BM25_K1 + 1)) / denom * qfreq
            if score >= MIN_SCORE:
                scored.append(ScoredChunk(chunk=record, score=score))
        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:top_k]


_index_lock = asyncio.Lock()
_index_cache: tuple[str, _BM25Index] | None = None


async def corpus_fingerprint(session: AsyncSession) -> str:
    result = await session.execute(
        select(
            func.count(RagDocument.id),
            func.coalesce(func.max(RagDocument.embedded_at), func.max(RagDocument.parsed_at)),
            func.coalesce(func.sum(RagDocument.char_count), 0),
        )
    )
    count, latest, chars = result.one()
    return f"{count}:{latest}:{chars}"


async def _load_records(session: AsyncSession) -> list[ChunkRecord]:
    result = await session.execute(
        select(RagChunk, RagDocument.semester, RagDocument.course)
        .join(RagDocument, RagDocument.id == RagChunk.document_id)
        .where(RagDocument.status == "embedded")
        .order_by(RagChunk.document_id, RagChunk.chunk_no)
    )
    records: list[ChunkRecord] = []
    for chunk, semester, course in result.all():
        records.append(
            ChunkRecord(
                id=str(chunk.id),
                document_id=str(chunk.document_id),
                book_title=chunk.book_title,
                discipline=chunk.discipline,
                lang=chunk.lang,
                kind=chunk.kind,
                parent_path=chunk.parent_path,
                page_no=chunk.page_no,
                content=chunk.content,
                semester=semester,
                course=course,
            )
        )
    return records


async def get_index(session: AsyncSession) -> _BM25Index:
    global _index_cache
    async with _index_lock:
        fingerprint = await corpus_fingerprint(session)
        if _index_cache is not None and _index_cache[0] == fingerprint:
            return _index_cache[1]
        records = await _load_records(session)
        index = _BM25Index(records)
        _index_cache = (fingerprint, index)
        logger.info("medrag bm25 index built: %d chunks", len(records))
        return index


async def search(
    session: AsyncSession,
    query: str,
    *,
    discipline: str | None = None,
    lang: str | None = None,
    kind: str | None = None,
    title: str | None = None,
    top_k: int = DEFAULT_TOP_K,
) -> list[ScoredChunk]:
    index = await get_index(session)
    # A book title mentioned in the query is the freshest explicit intent and
    # takes precedence over the sticky ``title`` param; the param only scopes
    # searches whose query names no book.
    anchors = index.detect_anchors(query)
    title_set: frozenset[str] | None = None
    effective_title = title
    if anchors:
        title_set = frozenset(_norm_text(anchor) for anchor in anchors)
        effective_title = None
    return index.search(
        tokenize(query),
        top_k=max(1, min(top_k, 50)),
        discipline=discipline,
        lang=lang,
        kind=kind,
        title=effective_title,
        title_set=title_set,
    )


async def detect_title_anchors(
    session: AsyncSession,
    query: str,
) -> list[str]:
    """Book titles auto-detected in ``query``."""
    index = await get_index(session)
    return index.detect_anchors(query)


def _longest_common_substring(a: str, b: str) -> str:
    if not a or not b:
        return ""
    previous = [0] * (len(b) + 1)
    best_len = 0
    best_end = 0
    for i, char_a in enumerate(a, start=1):
        current = [0] * (len(b) + 1)
        for j, char_b in enumerate(b, start=1):
            if char_a == char_b:
                current[j] = previous[j - 1] + 1
                if current[j] > best_len:
                    best_len = current[j]
                    best_end = i
        previous = current
    return a[best_end - best_len : best_end]


def title_anchor_param(query: str, titles: list[str]) -> str | None:
    """Reduce auto-detected book titles to one ``title`` filter value.

    A single match is used as-is. Multiple matches collapse to the longest
    fragment the query shares with any matched title — i.e. the book-name
    part the user actually typed — so the persisted anchor keeps covering
    the same document set without inventing a synthetic title. Returns
    ``None`` when no meaningful shared fragment exists.
    """
    if not titles:
        return None
    if len(titles) == 1:
        return titles[0][:200] or None
    best = ""
    for title in titles:
        fragment = _longest_common_substring(query, title)
        if len(fragment) > len(best):
            best = fragment
    best = best.rstrip("0123456789_-・/.,，。　 ")
    if len(best) < 6:
        return None
    return best[:200]


def reset_index_cache() -> None:
    """Test hook: drop the in-process index."""
    global _index_cache
    _index_cache = None
