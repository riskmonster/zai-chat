"""Med-rag ingest worker (procrastinate).

``ingest_medrag_corpus`` first syncs the on-disk catalog into
``rag_documents`` then ingests every pending/stale/failed document. Chunk
replacement per document is transactional, so a crashed run resumes cleanly:
completed documents stay ``embedded`` and are skipped on re-enqueue.
"""

import logging

from procrastinate.exceptions import AlreadyEnqueued
from sqlalchemy import select

from app.db.models.medrag import RagDocument
from app.db.session import async_session_factory
from app.domains.medrag import service
from app.task_queue import task_app

logger = logging.getLogger(__name__)


async def enqueue_medrag_ingest() -> None:
    try:
        await ingest_medrag_corpus.configure(
            queueing_lock="medrag-ingest",
            task_kwargs={},
        ).defer_async()
    except AlreadyEnqueued:
        return


@task_app.task(name="ingest_medrag_corpus", queue="medrag-ingest")
async def ingest_medrag_corpus(timestamp: int | None = None) -> None:
    _ = timestamp
    async with async_session_factory() as session:
        summary = await service.sync_catalog(session)
        logger.info(
            "medrag catalog sync: discovered=%d created=%d refreshed=%d unchanged=%d",
            summary.discovered,
            summary.created,
            summary.refreshed,
            summary.unchanged,
        )
        result = await service.ingest_pending(session)
        logger.info(
            "medrag ingest done: ingested=%d failed=%d chunks=%d",
            result["ingested"],
            result["failed"],
            result["chunks"],
        )


@task_app.periodic(
    cron="*/10 * * * *",
    periodic_id="recover_medrag_ingest",
    queue="maintenance",
)
@task_app.task(name="recover_medrag_ingest", queue="maintenance")
async def recover_medrag_ingest(timestamp: int) -> None:
    """Re-enqueue ingest when documents are pending but nothing is running."""
    _ = timestamp
    async with async_session_factory() as session:
        pending = await session.scalar(
            select(RagDocument.id)
            .where(RagDocument.status.in_(("pending", "stale")))
            .limit(1)
        )
    if pending is not None:
        await enqueue_medrag_ingest()
