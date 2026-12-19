"""Shared contracts for literature search tools."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class LiteratureHit:
    """Normalized citation across literature providers."""

    source: str  # "jstage" | "cinii" | "pubmed"
    title_ja: str
    title_en: str = ""
    authors: tuple[str, ...] = ()
    journal: str = ""
    year: str = ""
    doi: str = ""
    url: str = ""
    snippet: str = ""


@dataclass(frozen=True, slots=True)
class LiteratureSearchResult:
    hits: tuple[LiteratureHit, ...]
    total: int


class LiteratureSearchError(Exception):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        retryable: bool,
        provider_status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.provider_status = provider_status


class LiteratureSearchClient(Protocol):
    """Provider client: query in, normalized hits + reported total out."""

    async def search(
        self,
        query: str,
        *,
        count: int,
        request_id: str | None = None,
    ) -> LiteratureSearchResult: ...

    async def close(self) -> None: ...


def format_literature_note(
    *,
    source_label: str,
    result: LiteratureSearchResult,
    max_chars: int,
) -> str:
    """Render hits as a compact numbered list for prompt injection."""
    header = f"{source_label} 检索结果（共 {result.total} 条，返回前 {len(result.hits)} 条）"
    sections: list[str] = [header]
    for index, hit in enumerate(result.hits, start=1):
        title = hit.title_ja.strip() or hit.title_en.strip() or "(无标题)"
        lines = [f"{index}. {title}"]
        if hit.title_en and hit.title_en != title:
            lines.append(f"   EN: {hit.title_en}")
        meta: list[str] = []
        if hit.journal:
            meta.append(hit.journal)
        if hit.year:
            meta.append(hit.year)
        if meta:
            lines.append(f"   {' · '.join(meta)}")
        if hit.authors:
            lines.append(f"   作者: {'、'.join(hit.authors[:6])}")
        if hit.doi:
            lines.append(f"   DOI: {hit.doi}")
        if hit.url:
            lines.append(f"   {hit.url}")
        if hit.snippet:
            lines.append(f"   摘要: {hit.snippet}")
        sections.append("\n".join(lines))
    note = "\n\n".join(sections)
    if len(note) > max_chars:
        note = note[:max_chars].rstrip() + "…"
    return note
