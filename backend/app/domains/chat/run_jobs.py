from datetime import UTC, datetime, timedelta
from uuid import UUID

from procrastinate.exceptions import AlreadyEnqueued

from app.capabilities.mcp_modules import ensure_mcp_modules
from app.capabilities.tools import ToolHost
from app.core.config import get_settings
from app.core.events import RunEventPublisher
from app.db.session import async_session_factory
from app.domains.chat.generation import execute_run
from app.domains.chat.run_recovery import recover_stalled_runs
from app.repositories.chat.run_outbox import (
    list_pending_outbox,
    mark_outbox_dispatched,
    mark_outbox_retry,
)
from app.task_queue import task_app

_tool_host: ToolHost | None = None


def _host() -> ToolHost:
    global _tool_host
    if _tool_host is None:
        _tool_host = ToolHost(get_settings())
    return _tool_host


@task_app.task(
    name="execute_generation_run",
    queue="generation",
)
async def execute_generation_run_job(run_id: str) -> None:
    publisher = RunEventPublisher()
    await ensure_mcp_modules()
    await execute_run(UUID(run_id), _host().registry(), publisher)


async def enqueue_generation_run(run_id: UUID) -> None:
    try:
        await execute_generation_run_job.configure(
            queueing_lock=f"run:{run_id}",
            task_kwargs={"run_id": str(run_id)},
        ).defer_async()
    except AlreadyEnqueued:
        return


@task_app.periodic(
    cron="* * * * *",
    periodic_id="dispatch_pending_runs",
    queue="maintenance",
)
@task_app.task(name="dispatch_pending_runs", queue="maintenance")
async def dispatch_pending_runs(timestamp: int) -> None:
    _ = timestamp
    async with async_session_factory() as session:
        pending = await list_pending_outbox(session)

    for row in pending:
        try:
            await enqueue_generation_run(row.run_id)
        except Exception:
            async with async_session_factory() as session, session.begin():
                await mark_outbox_retry(
                    session,
                    run_id=row.run_id,
                    next_attempt_at=datetime.now(UTC) + timedelta(seconds=30),
                )
            continue

        async with async_session_factory() as session, session.begin():
            await mark_outbox_dispatched(session, run_id=row.run_id)


@task_app.periodic(
    cron="* * * * *",
    periodic_id="recover_stalled_runs",
    queue="maintenance",
)
@task_app.task(name="recover_stalled_runs", queue="maintenance")
async def recover_stalled_runs_job(timestamp: int) -> None:
    _ = timestamp
    for run_id in await recover_stalled_runs():
        await enqueue_generation_run(run_id)
