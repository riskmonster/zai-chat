from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Query, Request, status
from fastapi.responses import JSONResponse

from app.api.deps import Context7ClientDep, CurrentUserDep, RunEventBrokerDep, SessionDep
from app.core.errors import ApiError
from app.core.request_context import get_request_id
from app.schemas.common import ApiEnvelope
from app.schemas.run import MessageOut, MessagePageOut, SendMessageAcceptedOut, SendMessageRequest
from app.services.generation import create_context7_run, execute_context7_run
from app.services.message import get_message_page

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get(
    "/{conversation_id}/messages",
    response_model=ApiEnvelope[MessagePageOut],
)
async def list_messages(
    request: Request,
    conversation_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ApiEnvelope[MessagePageOut]:
    ensure_default_conversation(conversation_id, current_user.id)
    messages, next_cursor = await get_message_page(
        session,
        user_id=current_user.id,
        cursor=cursor,
        limit=limit,
    )
    return ApiEnvelope(
        data=MessagePageOut(
            items=[MessageOut.model_validate(message) for message in reversed(messages)],
            next_cursor=next_cursor,
        ),
        request_id=get_request_id(request),
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=ApiEnvelope[SendMessageAcceptedOut],
    status_code=status.HTTP_201_CREATED,
)
async def submit_message(
    request: Request,
    conversation_id: UUID,
    payload: SendMessageRequest,
    current_user: CurrentUserDep,
    session: SessionDep,
    context7_client: Context7ClientDep,
    broker: RunEventBrokerDep,
    background_tasks: BackgroundTasks,
) -> JSONResponse:
    ensure_default_conversation(conversation_id, current_user.id)
    request_id = get_request_id(request)
    run, user_message, assistant_message_id, is_created = await create_context7_run(
        session,
        user_id=current_user.id,
        conversation_id=conversation_id,
        client_message_id=payload.client_message_id,
        text=payload.content.text,
        request_id=request_id,
    )
    await session.commit()

    if is_created:
        background_tasks.add_task(execute_context7_run, run.id, context7_client, broker)

    envelope = ApiEnvelope(
        data=SendMessageAcceptedOut(
            user_message=MessageOut.model_validate(user_message),
            assistant_message_id=assistant_message_id,
            run_id=run.id,
        ),
        request_id=request_id,
    )
    return JSONResponse(
        status_code=status.HTTP_201_CREATED if is_created else status.HTTP_200_OK,
        content=envelope.model_dump(mode="json", by_alias=True),
    )


def ensure_default_conversation(conversation_id: UUID, user_id: UUID) -> None:
    if conversation_id != user_id:
        raise ApiError(404, "CONVERSATION_NOT_FOUND", "会话不存在")
