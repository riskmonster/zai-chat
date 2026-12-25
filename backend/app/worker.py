import asyncio
import logging
import sys

if sys.platform == "win32":
    # psycopg's async pool requires a selector loop; ProactorEventLoop is the
    # Windows default and cannot run it.
    asyncio.set_event_loop_policy(  # pyright: ignore[reportDeprecated]
        asyncio.WindowsSelectorEventLoopPolicy()
    )

from app.core.logging import configure_logging
from app.db.session import engine
from app.domains.chat.run_jobs import enqueue_generation_run
from app.domains.chat.run_recovery import recover_stalled_runs
from app.task_queue import task_app


async def run_worker() -> None:
    configure_logging()
    try:
        await task_app.open_async()
        for run_id in await recover_stalled_runs():
            await enqueue_generation_run(run_id)
        await task_app.run_worker_async(
            queues=["generation", "maintenance", "translation", "medrag-ingest"],
            concurrency=2,
            delete_jobs="successful",
            shutdown_graceful_timeout=30,
        )
    finally:
        await task_app.close_async()
        await engine.dispose()


def main() -> None:
    logging.getLogger(__name__).info("Starting generation worker")
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
