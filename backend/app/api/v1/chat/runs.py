from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Header, Query, Request, status
from fastapi.responses import StreamingResponse

from app.api.deps import RunDispatcherDep, RunEventBrokerDep, SessionDep
from app.core.errors import ApiError
from app.core.events import RunEventPublisher
from app.core.request_context import get_request_id
from app.db.models.generation_run import GenerationRun
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.chat.generation import cancel_generation_run, create_retry_run
from app.domains.chat.schemas.run import RetryRunRequest, RunOut
from app.repositories.chat.messages import get_message_by_id
from app.repositories.chat.runs import get_run_for_user
from app.schemas.common import ApiEnvelope

router = APIRouter(prefix="/runs", tags=["Runs"])
SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


@router.get("/{run_id}", response_model=ApiEnvelope[RunOut], operation_id="getRun")
async def get_run(
    request: Request,
    run_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[RunOut]:
    run = await require_run(session, run_id=run_id, user_id=current_user.id)
    return ApiEnvelope(data=to_run_out(run), request_id=get_request_id(request))


@router.get("/{run_id}/events", operation_id="streamRunEvents")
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
    if not await broker.has_events(run_id):
        await seed_run_events(session, run)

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


@router.post("/{run_id}/cancel", response_model=ApiEnvelope[RunOut], operation_id="cancelRun")
async def cancel_run(
    request: Request,
    run_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[RunOut]:
    run = await cancel_generation_run(session, run_id=run_id, user_id=current_user.id)
    await session.commit()
    return ApiEnvelope(data=to_run_out(run), request_id=get_request_id(request))


@router.post(
    "/{run_id}/retry",
    operation_id="retryRun",
    response_model=ApiEnvelope[RunOut],
    status_code=status.HTTP_201_CREATED,
)
async def retry_run(
    request: Request,
    run_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
    dispatcher: RunDispatcherDep,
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
    await dispatcher.dispatch(run.id)
    return ApiEnvelope(data=to_run_out(run), request_id=request_id)


async def require_run(session: SessionDep, *, run_id: UUID, user_id: UUID) -> GenerationRun:
    run = await get_run_for_user(session, run_id=run_id, user_id=user_id)
    if run is None:
        raise ApiError(404, "RUN_NOT_FOUND", "生成任务不存在")
    return run


async def seed_run_events(
    session: SessionDep,
    run: GenerationRun,
) -> None:
    """Persist replayable events for runs created before event sourcing."""
    publisher = RunEventPublisher()
    await publisher.publish(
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
        await publisher.publish(
            run_id=run.id,
            event_type="delta",
            message_id=run.assistant_message_id,
            data={"text": text},
        )
    if run.status == "failed":
        await publisher.publish(
            run_id=run.id,
            event_type="error",
            message_id=run.assistant_message_id,
            data={
                "code": run.error_code or "RUN_FAILED",
                "message": run.error_message or "生成失败",
                "retryable": True,
            },
        )
        return
    await publisher.publish(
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
        raise ApiError(400, "LAST_EVENT_ID_INVALID", "Last-Event-ID 无效") from error


def to_run_out(run: GenerationRun) -> RunOut:
    return RunOut.model_validate(run)
