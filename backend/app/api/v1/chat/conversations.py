from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status
from fastapi.responses import JSONResponse

from app.api.deps import (
    RunDispatcherDep,
    SessionDep,
)
from app.core.request_context import get_request_id
from app.domains.auth.dependencies import CurrentUserDep
from app.domains.chat.document_translation import (
    dispatch_document_translation,
    dispatch_unsupported_document_translation,
    is_document_translation_request,
    load_attachment_files,
    load_carried_attachment_files,
    resolve_doc_type,
    unsupported_document_translation_target,
)
from app.domains.chat.generation import create_generation_run
from app.domains.chat.message import (
    create_new_conversation,
    delete_user_conversation,
    get_message_page,
    list_conversation_page,
    rename_user_conversation,
    require_conversation,
)
from app.domains.chat.schemas.conversation import (
    ConversationOut,
    ConversationPageOut,
    CreateConversationRequest,
    UpdateConversationRequest,
)
from app.domains.chat.schemas.run import (
    MessageOut,
    MessagePageOut,
    SendMessageAcceptedOut,
    SendMessageRequest,
    TranslationJobAcceptedOut,
)
from app.schemas.common import ApiEnvelope

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.get("", response_model=ApiEnvelope[ConversationPageOut], operation_id="listConversations")
async def list_conversations(
    request: Request,
    current_user: CurrentUserDep,
    session: SessionDep,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ApiEnvelope[ConversationPageOut]:
    conversations, next_cursor = await list_conversation_page(
        session,
        user_id=current_user.id,
        cursor=cursor,
        limit=limit,
    )
    return ApiEnvelope(
        data=ConversationPageOut(
            items=[ConversationOut.model_validate(item) for item in conversations],
            next_cursor=next_cursor,
        ),
        request_id=get_request_id(request),
    )


@router.post(
    "",
    operation_id="createConversation",
    response_model=ApiEnvelope[ConversationOut],
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    request: Request,
    payload: CreateConversationRequest,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[ConversationOut]:
    conversation = await create_new_conversation(
        session,
        user_id=current_user.id,
        title=payload.title,
    )
    await session.commit()
    return ApiEnvelope(
        data=ConversationOut.model_validate(conversation),
        request_id=get_request_id(request),
    )


@router.get(
    "/{conversation_id}",
    response_model=ApiEnvelope[ConversationOut],
    operation_id="getConversation",
)
async def get_conversation(
    request: Request,
    conversation_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[ConversationOut]:
    conversation = await require_conversation(
        session,
        conversation_id=conversation_id,
        user_id=current_user.id,
    )
    return ApiEnvelope(
        data=ConversationOut.model_validate(conversation),
        request_id=get_request_id(request),
    )


@router.put(
    "/{conversation_id}",
    response_model=ApiEnvelope[ConversationOut],
    operation_id="updateConversation",
)
async def update_conversation(
    request: Request,
    conversation_id: UUID,
    payload: UpdateConversationRequest,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ApiEnvelope[ConversationOut]:
    conversation = await require_conversation(
        session,
        conversation_id=conversation_id,
        user_id=current_user.id,
    )
    conversation = await rename_user_conversation(
        session,
        conversation=conversation,
        title=payload.title,
    )
    await session.commit()
    return ApiEnvelope(
        data=ConversationOut.model_validate(conversation),
        request_id=get_request_id(request),
    )


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteConversation",
)
async def delete_conversation(
    conversation_id: UUID,
    current_user: CurrentUserDep,
    session: SessionDep,
) -> Response:
    conversation = await require_conversation(
        session,
        conversation_id=conversation_id,
        user_id=current_user.id,
    )
    await delete_user_conversation(session, conversation=conversation)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{conversation_id}/messages",
    operation_id="listMessages",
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
    await require_conversation(
        session,
        conversation_id=conversation_id,
        user_id=current_user.id,
    )
    messages, next_cursor = await get_message_page(
        session,
        user_id=current_user.id,
        conversation_id=conversation_id,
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
    operation_id="submitMessage",
    response_model=ApiEnvelope[SendMessageAcceptedOut],
    status_code=status.HTTP_201_CREATED,
)
async def submit_message(
    request: Request,
    conversation_id: UUID,
    payload: SendMessageRequest,
    current_user: CurrentUserDep,
    session: SessionDep,
    dispatcher: RunDispatcherDep,
) -> JSONResponse:
    conversation = await require_conversation(
        session,
        conversation_id=conversation_id,
        user_id=current_user.id,
    )
    request_id = get_request_id(request)

    attachment_ids = payload.attachment_ids or []
    carried = False
    if attachment_ids:
        files = await load_attachment_files(
            session, user_id=current_user.id, file_ids=attachment_ids
        )
    else:
        # One-hop inheritance: collect-form replies and follow-up questions
        # resubmit no file ids, so inherit the previous message's attachments.
        files = await load_carried_attachment_files(
            session,
            user_id=current_user.id,
            conversation_id=conversation_id,
        )
        carried = bool(files)
    attachment_dicts = [
        {
            "fileId": str(file.id),
            "fileName": file.filename,
            "kind": file.kind,
            **({"carried": True} if carried else {}),
        }
        for file in files
    ]

    effective_skill_id = (
        payload.skill_id
        if payload.skill_id is not None
        else conversation.skill_id
    )
    effective_sub_skill_id = (
        payload.sub_skill_id
        if payload.sub_skill_id is not None
        else conversation.sub_skill_id
    )
    effective_params: dict[str, object] = {
        **(conversation.skill_params or {}),
        **(payload.params or {}),
    }
    eligible_files = [file for file in files if file.kind in ("pdf", "image")]
    if eligible_files and is_document_translation_request(
        text=payload.content.text,
        skill_id=effective_skill_id,
        params=effective_params,
        explicit_params=payload.params,
    ):
        user_message, assistant_message, jobs, user_created = (
            await dispatch_document_translation(
                session,
                user_id=current_user.id,
                openid=current_user.openid,
                conversation_id=conversation_id,
                client_message_id=payload.client_message_id,
                text=payload.content.text,
                files=files,
                doc_type=resolve_doc_type(
                    effective_params, sub_skill_id=effective_sub_skill_id
                ),
                request_id=request_id,
                carried=carried,
            )
        )
        envelope = ApiEnvelope(
            data=SendMessageAcceptedOut(
                user_message=MessageOut.model_validate(user_message),
                assistant_message_id=assistant_message.id,
                run_id=None,
                translation_jobs=[
                    TranslationJobAcceptedOut(
                        job_id=job.id,
                        file_id=job.file_id,
                        file_name=job.filename,
                        status=job.status,
                    )
                    for job in jobs
                ],
            ),
            request_id=request_id,
        )
        return JSONResponse(
            status_code=(
                status.HTTP_201_CREATED if user_created else status.HTTP_200_OK
            ),
            content=envelope.model_dump(mode="json", by_alias=True),
        )

    if eligible_files:
        unsupported_target = unsupported_document_translation_target(
            text=payload.content.text,
            skill_id=effective_skill_id,
            params=effective_params,
            explicit_params=payload.params,
        )
        if unsupported_target is not None:
            user_message, assistant_message, user_created = (
                await dispatch_unsupported_document_translation(
                    session,
                    user_id=current_user.id,
                    openid=current_user.openid,
                    conversation_id=conversation_id,
                    client_message_id=payload.client_message_id,
                    text=payload.content.text,
                    files=files,
                    attachments=attachment_dicts,
                    target_label=unsupported_target,
                    request_id=request_id,
                )
            )
            envelope = ApiEnvelope(
                data=SendMessageAcceptedOut(
                    user_message=MessageOut.model_validate(user_message),
                    assistant_message_id=assistant_message.id,
                    run_id=None,
                    translation_jobs=[],
                ),
                request_id=request_id,
            )
            return JSONResponse(
                status_code=(
                    status.HTTP_201_CREATED if user_created else status.HTTP_200_OK
                ),
                content=envelope.model_dump(mode="json", by_alias=True),
            )

    run, user_message, assistant_message_id, is_created = await create_generation_run(
        session,
        user_id=current_user.id,
        openid=current_user.openid,
        conversation_id=conversation_id,
        client_message_id=payload.client_message_id,
        text=payload.content.text,
        skill_id=payload.skill_id,
        sub_skill_id=payload.sub_skill_id,
        params=payload.params,
        request_id=request_id,
        attachments=attachment_dicts or None,
    )
    await session.commit()

    if is_created:
        await dispatcher.dispatch(run.id)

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
