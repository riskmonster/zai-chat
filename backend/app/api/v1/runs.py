from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Body, Header, Query, Request, status
from fastapi.responses import StreamingResponse

from app.api.deps import Context7ClientDep, CurrentUserDep, RunEventBrokerDep, SessionDep
from app.core.errors import ApiError
from app.core.request_context import get_request_id
from app.db.models.generation_run import GenerationRun
from app.repositories.messages import get_message_by_id
from app.repositories.runs import get_run_for_user
from app.schemas.common import ApiEnvelope
from app.schemas.run import RetryRunRequest, RunOut
from app.services.generation import (
    cancel_context7_run,
    create_retry_run,
    execute_context7_run,
)
from app.services.run_events import RunEventBroker

router = APIRouter(prefix="/runs", tags=["Runs"])
SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


@router.get("/{run_id}", response_model=ApiEnvelope[RunOut])
async def get_run(
    request: Request,
    run_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[RunOut]:
    run = await require_run(session, run_id=run_id, user_id=current_user.id)
    return ApiEnvelope(data=to_run_out(run), request_id=get_request_id(request))


@router.get("/{run_id}/events")
async def stream_run_events(
    request: Request,
    run_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
    broker: RunEventBrokerDep,
    after: Annotated[int, Query(ge=0)] = 0,
    last_event_id: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    run = await require_run(session, run_id=run_id, user_id=current_user.id)
    if not broker.has_events(run_id):
        await seed_run_events(session, broker, run)

    resume_after = parse_resume_sequence(after, last_event_id)

    async def generate() -> AsyncGenerator[str, None]:
        channel = broker.channel(run_id)
        async for event in channel.subscribe(after=resume_after):
            if event is None:
                yield broker.heartbeat_event(run_id).to_sse()
                continue
            yield event.to_sse()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@router.post("/{run_id}/cancel", response_model=ApiEnvelope[RunOut])
async def cancel_run(
    request: Request,
    run_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[RunOut]:
    run = await cancel_context7_run(session, run_id=run_id, user_id=current_user.id)
    await session.commit()
    return ApiEnvelope(data=to_run_out(run), request_id=get_request_id(request))


@router.post(
    "/{run_id}/retry",
    response_model=ApiEnvelope[RunOut],
    status_code=status.HTTP_201_CREATED,
)
async def retry_run(
    request: Request,
    run_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
    context7_client: Context7ClientDep,
    broker: RunEventBrokerDep,
    background_tasks: BackgroundTasks,
    _payload: Annotated[RetryRunRequest | None, Body()] = None,
) -> ApiEnvelope[RunOut]:
    request_id = get_request_id(request)
    run, _assistant_message_id = await create_retry_run(
        session,
        source_run_id=run_id,
        user_id=current_user.id,
        request_id=request_id,
    )
    await session.commit()
    background_tasks.add_task(execute_context7_run, run.id, context7_client, broker)
    return ApiEnvelope(data=to_run_out(run), request_id=request_id)


async def require_run(session: SessionDep, *, run_id: UUID, user_id: UUID) -> GenerationRun:
    run = await get_run_for_user(session, run_id=run_id, user_id=user_id)
    if run is None:
        raise ApiError(404, "RUN_NOT_FOUND", "生成任务不存在")
    return run


async def seed_run_events(
    session: SessionDep,
    broker: RunEventBroker,
    run: GenerationRun,
) -> None:
    await broker.publish(
        run_id=run.id,
        event_type="meta",
        message_id=run.assistant_message_id,
        data={
            "messageId": str(run.assistant_message_id),
            "modelAlias": run.model_alias,
            "requestId": run.request_id,
        },
    )
    if run.status not in ("completed", "cancelled", "failed"):
        return

    assistant_message = await get_message_by_id(
        session,
        message_id=run.assistant_message_id,
        user_id=run.user_id,
    )
    text = assistant_message.content.get("text", "") if assistant_message is not None else ""
    if text:
        await broker.publish(
            run_id=run.id,
            event_type="delta",
            message_id=run.assistant_message_id,
            data={"text": text},
        )
    if run.status == "failed":
        await broker.publish(
            run_id=run.id,
            event_type="error",
            message_id=run.assistant_message_id,
            data={
                "code": run.error_code or "CONTEXT7_UNAVAILABLE",
                "message": run.error_message or "Context7 暂时不可用",
                "retryable": True,
            },
        )
        return
    await broker.publish(
        run_id=run.id,
        event_type="done",
        message_id=run.assistant_message_id,
        data={
            "status": run.status,
            "completedAt": (run.completed_at or datetime.now(UTC)).isoformat(),
        },
    )


def parse_resume_sequence(after: int, last_event_id: str | None) -> int:
    if last_event_id is None:
        return after
    try:
        return max(after, int(last_event_id))
    except ValueError as error:
        raise ApiError(400, "LAST_EVENT_ID_INVALID", "Last-Event ID 无效") from error


def to_run_out(run: GenerationRun) -> RunOut:
    return RunOut.model_validate(run)
