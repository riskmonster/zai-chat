"""Key-based queries over the ``corpus_*`` metadata tables."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.rag_document import (
    CorpusCollection,
    CorpusDiscipline,
    CorpusItem,
)


async def get_item_by_path(session: AsyncSession, corpus_path: str) -> CorpusItem | None:
    """Fetch one corpus item by its unique ``corpus_path`` key."""
    return await session.scalar(
        select(CorpusItem)
        .where(CorpusItem.corpus_path == corpus_path)
        .options(
            selectinload(CorpusItem.collection),
            selectinload(CorpusItem.discipline),
        )
    )


async def find_by_title_key(
    session: AsyncSession,
    title_key: str,
    *,
    lang: str | None = None,
    kind: str | None = None,
    limit: int = 50,
) -> list[CorpusItem]:
    """Find corpus items whose normalized ``title_key`` matches."""
    query = (
        select(CorpusItem)
        .where(CorpusItem.title_key == title_key)
        .order_by(CorpusItem.corpus_path)
        .limit(min(limit, 200))
    )
    if lang:
        query = query.where(CorpusItem.lang == lang)
    if kind:
        query = query.where(CorpusItem.kind == kind)
    return list((await session.execute(query)).scalars().all())


async def list_items(
    session: AsyncSession,
    *,
    discipline: str | None = None,
    lang: str | None = None,
    kind: str | None = None,
    collection: str | None = None,
    textbook_ref: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[CorpusItem]:
    """List corpus items with optional filters (keyset pagination by path)."""
    query = select(CorpusItem).order_by(CorpusItem.corpus_path)
    if discipline:
        query = query.join(CorpusDiscipline).where(CorpusDiscipline.name == discipline)
    if collection:
        query = query.join(CorpusCollection).where(CorpusCollection.key == collection)
    if lang:
        query = query.where(CorpusItem.lang == lang)
    if kind:
        query = query.where(CorpusItem.kind == kind)
    if textbook_ref:
        query = query.where(CorpusItem.textbook_ref == textbook_ref)
    query = query.limit(min(limit, 1000)).offset(max(offset, 0))
    return list((await session.execute(query)).scalars().all())


async def get_item_id(session: AsyncSession, corpus_path: str) -> UUID | None:
    """Return the corpus item id for a path, or ``None``."""
    return await session.scalar(
        select(CorpusItem.id).where(CorpusItem.corpus_path == corpus_path)
    )


__all__ = [
    "find_by_title_key",
    "get_item_by_path",
    "get_item_id",
    "list_items",
]
