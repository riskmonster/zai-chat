from typing import Annotated

from fastapi import APIRouter, Query, Request, status
from fastapi.responses import JSONResponse

from app.api.deps import RunDispatcherDep, SessionDep
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.chat.generation import create_generation_run
from app.domains.chat.message import get_message_page
from app.domains.chat.schemas.message import (
    CreatePersistedMessageRequest,
    PersistedMessageData,
    PersistedMessageOut,
    PersistedMessagePage,
)
from app.repositories.chat.conversations import ensure_default_conversation
from app.repositories.chat.messages import get_message_by_id
from app.schemas.common import ApiEnvelope

router = APIRouter(prefix="/messages", tags=["Messages"])


@router.post(
    "",
    operation_id="persistMessage",
    response_model=ApiEnvelope[PersistedMessageData],
    status_code=status.HTTP_201_CREATED,
)
async def create_persisted_message(
    request: Request,
    payload: CreatePersistedMessageRequest,
    current_user: CurrentUserDep,
    session: SessionDep,
    dispatcher: RunDispatcherDep,
) -> JSONResponse:
    request_id = get_request_id(request)
    conversation = await ensure_default_conversation(session, user_id=current_user.id)
    run, user_message, assistant_message_id, is_created = await create_generation_run(
        session,
        user_id=current_user.id,
        openid=current_user.openid,
        conversation_id=conversation.id,
        client_message_id=payload.client_message_id,
        text=payload.content.text,
        skill_id=None,
        request_id=request_id,
    )
    await session.commit()

    if is_created:
        await dispatcher.dispatch(run.id)

    assistant_message = await get_message_by_id(
        session,
        message_id=assistant_message_id,
        user_id=current_user.id,
    )
    if assistant_message is None:
        raise RuntimeError("assistant message missing after run creation")

    envelope = ApiEnvelope(
        data=PersistedMessageData(
            user_message=PersistedMessageOut.model_validate(user_message),
            assistant_message=PersistedMessageOut.model_validate(assistant_message),
        ),
        request_id=request_id,
    )
    status_code = status.HTTP_201_CREATED if is_created else status.HTTP_200_OK
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json", by_alias=True),
    )


@router.get(
    "",
    response_model=ApiEnvelope[PersistedMessagePage],
    operation_id="listPersistedMessages",
)
async def list_persisted_messages(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ApiEnvelope[PersistedMessagePage]:
    conversation = await ensure_default_conversation(session, user_id=current_user.id)
    messages, next_cursor = await get_message_page(
        session,
        user_id=current_user.id,
        conversation_id=conversation.id,
        cursor=cursor,
        limit=limit,
    )
    return ApiEnvelope(
        data=PersistedMessagePage(
            items=[PersistedMessageOut.model_validate(message) for message in messages],
            next_cursor=next_cursor,
        ),
        request_id=get_request_id(request),
    )
