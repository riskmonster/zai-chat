import logging
import os
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.prompts import (
    DEFAULT_SKILL_ID,
    SkillParamsError,
    find_sub_skill,
    get_global_prompt,
    get_skill_manifest,
    merge_skill_params,
    render_skill_prompt,
    validate_skill_params,
)
from app.capabilities.tools import ToolContext, ToolRegistry, dispatch_run_tools
from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.db.models.generation_run import GenerationRun
from app.db.models.message import Message
from app.db.session import async_session_factory
from app.repositories.messages import (
    get_message_by_id,
    list_conversation_history,
    update_assistant_message,
)
from app.repositories.model_configs import get_model_config
from app.repositories.runs import (
    claim_run_for_execution,
    count_user_runs_since,
    create_run,
    get_latest_run_for_user_message,
    get_run_by_id,
    get_run_for_user,
    mark_run_terminal,
    request_run_cancel,
)
from app.schemas.message import message_content_to_text
from app.services.content_security import check_message_content
from app.services.llm import (
    KEY_SOURCE_PLATFORM,
    LlmChatMessage,
    LlmError,
    ModelCredentialError,
    UserLlmCredential,
    platform_default_credential,
    resolve_user_llm_credential,
    stream_chat_completion,
)
from app.services.llm.answer_check import AnswerIssue, check_answer_content
from app.services.llm.structured import (
    ENVELOPE_RESPONSE_FORMAT,
    envelope_output_instruction,
    markdown_message_content,
    parse_envelope_content,
)
from app.services.message import (
    persist_assistant_message,
    persist_message,
    require_conversation,
)
from app.services.run_events import RunEventPublisher

logger = logging.getLogger(__name__)

CANCEL_CHECK_INTERVAL_SECONDS = 1.0


async def create_generation_run(
    session: AsyncSession,
    *,
    user_id: UUID,
    openid: str,
    conversation_id: UUID,
    client_message_id: UUID,
    text: str,
    skill_id: str | None,
    sub_skill_id: str | None = None,
    params: dict[str, object] | None = None,
    request_id: str,
) -> tuple[GenerationRun, Message, UUID, bool]:
    await require_conversation(session, conversation_id=conversation_id, user_id=user_id)
    manifest = get_skill_manifest(skill_id)
    if manifest is None:
        raise ApiError(400, "SKILL_UNKNOWN", "未知的技能")

    sub_skill = find_sub_skill(manifest, sub_skill_id)
    if sub_skill_id is not None and sub_skill is None:
        raise ApiError(400, "SKILL_SUB_UNKNOWN", "未知的技能子类")

    effective_params = merge_skill_params(manifest, sub_skill=sub_skill, params=params)
    try:
        validate_skill_params(manifest, effective_params)
    except SkillParamsError as error:
        raise ApiError(400, "SKILL_PARAMS_INVALID", "技能参数不合法") from error

    model_config = await get_model_config(session, user_id=user_id)
    if model_config is not None and model_config.is_enabled:
        credential_source = model_config.key_source
    else:
        credential_source = (
            KEY_SOURCE_PLATFORM if platform_default_credential() is not None else None
        )
    await _check_platform_quota(
        session,
        user_id=user_id,
        credential_source=credential_source,
    )

    await check_message_content(openid=openid, content=text)

    user_message, _ = await persist_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        client_message_id=client_message_id,
        text=text,
        request_id=request_id,
    )
    existing_run = await get_latest_run_for_user_message(
        session,
        user_id=user_id,
        user_message_id=user_message.id,
    )
    if existing_run is not None:
        return existing_run, user_message, existing_run.assistant_message_id, False

    run_id = uuid4()
    assistant_message = await persist_assistant_message(
        session,
        user_id=user_id,
        conversation_id=conversation_id,
        user_message_id=user_message.id,
        client_message_id=uuid5(NAMESPACE_URL, f"assistant-run:{run_id}"),
        text="",
        status="pending",
        request_id=request_id,
    )
    run = await create_run(
        session,
        run_id=run_id,
        user_id=user_id,
        conversation_id=conversation_id,
        user_message_id=user_message.id,
        assistant_message_id=assistant_message.id,
        request_id=request_id,
    )
    run.skill_id = manifest.skill_id
    run.skill_version = manifest.version
    run.manifest_digest = manifest.manifest_digest
    run.sub_skill_id = sub_skill.sub_skill_id if sub_skill is not None else None
    run.skill_params = effective_params or None
    run.credential_source = credential_source
    await session.flush()
    return run, user_message, assistant_message.id, True


async def _check_platform_quota(
    session: AsyncSession,
    *,
    user_id: UUID,
    credential_source: str | None,
) -> None:
    if credential_source != KEY_SOURCE_PLATFORM:
        return
    settings = get_settings()
    day_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    used = await count_user_runs_since(
        session,
        user_id=user_id,
        since=day_start,
        credential_source=KEY_SOURCE_PLATFORM,
    )
    if used >= settings.platform_llm_daily_message_limit:
        raise ApiError(
            429,
            "MODEL_QUOTA_EXCEEDED",
            "今日平台模型额度已用完，请配置自己的 API Key 或明天再试",
        )


async def create_retry_run(
    session: AsyncSession,
    *,
    source_run_id: UUID,
    user_id: UUID,
    request_id: str,
) -> tuple[GenerationRun, UUID]:
    source_run = await get_run_for_user(
        session,
        run_id=source_run_id,
        user_id=user_id,
    )
    if source_run is None:
        raise ApiError(404, "RUN_NOT_FOUND", "生成任务不存在")
    if source_run.status in ("queued", "streaming"):
        raise ApiError(409, "RUN_IN_PROGRESS", "生成任务仍在进行中")

    run_id = uuid4()
    assistant_message = await persist_assistant_message(
        session,
        user_id=user_id,
        conversation_id=source_run.conversation_id,
        user_message_id=source_run.user_message_id,
        client_message_id=uuid5(NAMESPACE_URL, f"assistant-run:{run_id}"),
        text="",
        status="pending",
        request_id=request_id,
    )
    run = await create_run(
        session,
        run_id=run_id,
        user_id=user_id,
        conversation_id=source_run.conversation_id,
        user_message_id=source_run.user_message_id,
        assistant_message_id=assistant_message.id,
        request_id=request_id,
    )
    run.skill_id = source_run.skill_id
    run.skill_version = source_run.skill_version
    run.manifest_digest = source_run.manifest_digest
    run.sub_skill_id = source_run.sub_skill_id
    run.skill_params = (
        dict(source_run.skill_params) if source_run.skill_params is not None else None
    )
    run.credential_source = source_run.credential_source
    await session.flush()
    return run, assistant_message.id


async def cancel_generation_run(
    session: AsyncSession,
    *,
    run_id: UUID,
    user_id: UUID,
) -> GenerationRun:
    run = await request_run_cancel(session, run_id=run_id, user_id=user_id)
    if run is None:
        raise ApiError(404, "RUN_NOT_FOUND", "生成任务不存在")
    if run.status == "cancelled":
        await update_assistant_message(
            session,
            message_id=run.assistant_message_id,
            user_id=user_id,
            text="",
            status="cancelled",
        )
    return run


class RunPreparationError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PreparedRun:
    run: GenerationRun
    question: str
    history: list[Message]
    user_id: UUID
    conversation_id: UUID
    assistant_message_id: UUID
    request_id: str
    skill_id: str
    sub_skill_id: str | None
    skill_params: dict[str, object] | None


async def prepare_run(run_id: UUID) -> PreparedRun:
    settings = get_settings()
    async with async_session_factory() as session, session.begin():
        run = await get_run_by_id(session, run_id=run_id)
        if run is None:
            raise RunPreparationError
        if run.cancel_requested:
            await _finalize_cancelled(session, run)
            raise RunPreparationError

        claimed = await claim_run_for_execution(
            session,
            run_id=run_id,
            lease_owner=f"worker:{os.getpid()}:{uuid4().hex[:8]}",
            lease_seconds=settings.run_worker_lease_seconds,
        )
        if not claimed:
            raise RunPreparationError

        user_message = await get_message_by_id(
            session,
            message_id=run.user_message_id,
            user_id=run.user_id,
        )
        if user_message is None:
            raise RunPreparationError

        history = await list_conversation_history(
            session,
            user_id=run.user_id,
            conversation_id=run.conversation_id,
            limit=settings.llm_context_message_limit,
            exclude_message_id=user_message.id,
        )
        await update_assistant_message(
            session,
            message_id=run.assistant_message_id,
            user_id=run.user_id,
            text="",
            status="streaming",
        )
        return PreparedRun(
            run=run,
            question=message_content_to_text(user_message.content),
            history=history,
            user_id=run.user_id,
            conversation_id=run.conversation_id,
            assistant_message_id=run.assistant_message_id,
            request_id=run.request_id,
            skill_id=run.skill_id or DEFAULT_SKILL_ID,
            sub_skill_id=run.sub_skill_id,
            skill_params=(dict(run.skill_params) if run.skill_params is not None else None),
        )


async def _finalize_cancelled(session: AsyncSession, run: GenerationRun) -> None:
    completed_at = datetime.now(UTC)
    await update_assistant_message(
        session,
        message_id=run.assistant_message_id,
        user_id=run.user_id,
        text="",
        status="cancelled",
        now=completed_at,
    )
    run.status = "cancelled"
    run.completed_at = completed_at
    run.updated_at = completed_at
    await session.flush()


async def execute_run(
    run_id: UUID,
    tools: ToolRegistry,
    publisher: RunEventPublisher,
) -> None:
    settings = get_settings()
    try:
        prepared = await prepare_run(run_id)
    except RunPreparationError:
        return

    credential: UserLlmCredential | None = None
    credential_error: ModelCredentialError | None = None
    try:
        async with async_session_factory() as session:
            credential = await resolve_user_llm_credential(session, user_id=prepared.user_id)
    except ModelCredentialError as error:
        credential_error = error
    except Exception:
        logger.exception("model credential resolution failed run_id=%s", run_id)
        credential_error = ModelCredentialError(
            "MODEL_CREDENTIALS_INVALID",
            "模型凭据不可用，请检查模型设置",
        )

    if credential is None:
        await publisher.publish(
            run_id=run_id,
            event_type="meta",
            message_id=prepared.assistant_message_id,
            data={
                "messageId": str(prepared.assistant_message_id),
                "modelAlias": "unconfigured",
                "requestId": prepared.request_id,
            },
        )
        code = "MODEL_NOT_CONFIGURED"
        message = "尚未配置模型，请先在模型设置中添加 API Key"
        if credential_error is not None:
            code = credential_error.code
            message = credential_error.message
        await _stamp_model_alias(run_id, "unconfigured")
        await _fail_run(
            run_id=run_id,
            prepared=prepared,
            publisher=publisher,
            code=code,
            message=message,
            retryable=False,
        )
        return

    await _stamp_model_alias(prepared.run.id, credential.model_alias)
    await publisher.publish(
        run_id=run_id,
        event_type="meta",
        message_id=prepared.assistant_message_id,
        data={
            "messageId": str(prepared.assistant_message_id),
            "modelAlias": credential.model_alias,
            "requestId": prepared.request_id,
        },
    )

    tool_ctx = ToolContext(
        run_id=run_id,
        assistant_message_id=prepared.assistant_message_id,
        user_id=prepared.user_id,
        question=prepared.question,
        skill_id=prepared.skill_id,
        sub_skill_id=prepared.sub_skill_id,
        params=prepared.skill_params or {},
        request_id=prepared.request_id,
    )
    context_notes = await dispatch_run_tools(
        tool_ctx,
        registry=tools,
        publisher=publisher,
    )
    if await _is_cancel_requested(run_id):
        await _finalize_stream_cancelled(run_id, prepared, publisher)
        return

    messages = _build_messages(prepared, context_notes)

    await _stream_llm_answer(
        run_id=run_id,
        prepared=prepared,
        credential=credential,
        messages=messages,
        publisher=publisher,
        settings=settings,
    )


async def _stamp_model_alias(run_id: UUID, model_alias: str) -> None:
    async with async_session_factory() as session, session.begin():
        run = await get_run_by_id(session, run_id=run_id)
        if run is not None:
            run.model_alias = model_alias
            run.updated_at = datetime.now(UTC)


async def _is_cancel_requested(run_id: UUID) -> bool:
    async with async_session_factory() as session:
        run = await get_run_by_id(session, run_id=run_id)
        return run is not None and run.cancel_requested


def _build_messages(
    prepared: PreparedRun,
    context_notes: list[str],
) -> list[LlmChatMessage]:
    manifest = get_skill_manifest(prepared.skill_id)
    system_parts = [get_global_prompt()]
    if manifest is not None:
        system_parts.append(
            render_skill_prompt(
                manifest,
                prepared.skill_params or {},
                sub_skill=find_sub_skill(manifest, prepared.sub_skill_id),
            )
        )
    system_parts.append(
        envelope_output_instruction(manifest.output_types if manifest is not None else None)
    )
    system_content = "\n\n".join(part for part in system_parts if part)
    for note in context_notes:
        system_content += f"\n\n{note}"
    messages = [LlmChatMessage(role="system", content=system_content)]
    for history in prepared.history:
        role = "assistant" if history.role == "assistant" else "user"
        text = message_content_to_text(history.content)
        if text:
            messages.append(LlmChatMessage(role=role, content=text))
    messages.append(LlmChatMessage(role="user", content=prepared.question))
    return messages


async def _stream_llm_answer(
    *,
    run_id: UUID,
    prepared: PreparedRun,
    credential: UserLlmCredential,
    messages: list[LlmChatMessage],
    publisher: RunEventPublisher,
    settings: Settings,
) -> None:
    answer_parts: list[str] = []
    last_cancel_check = time.monotonic()
    cancelled = False
    stream_error: LlmError | None = None

    try:
        stream = stream_chat_completion(
            credential,
            messages,
            max_tokens=settings.llm_max_tokens,
            timeout_seconds=settings.llm_request_timeout_seconds,
            response_format=ENVELOPE_RESPONSE_FORMAT,
        )
        async for chunk in stream:
            now = time.monotonic()
            if now - last_cancel_check >= CANCEL_CHECK_INTERVAL_SECONDS:
                last_cancel_check = now
                if await _is_cancel_requested(run_id):
                    cancelled = True
                    break
            if chunk.text:
                # Structured payloads are validated only after the stream
                # completes; raw JSON deltas are never forwarded.
                answer_parts.append(chunk.text)
            if chunk.usage:
                await publisher.publish(
                    run_id=run_id,
                    event_type="usage",
                    message_id=prepared.assistant_message_id,
                    data={
                        "inputTokens": chunk.usage.get("promptTokens", 0),
                        "outputTokens": chunk.usage.get("completionTokens", 0),
                    },
                )
    except LlmError as error:
        stream_error = error
    except Exception:
        logger.exception("unexpected llm stream failure run_id=%s", run_id)
        stream_error = LlmError(
            code="MODEL_INTERNAL_ERROR",
            message="模型生成失败，请稍后重试",
            retryable=True,
        )

    if cancelled:
        await _finalize_stream_cancelled(run_id, prepared, publisher)
        return
    if stream_error is not None:
        await _fail_run(
            run_id=run_id,
            prepared=prepared,
            publisher=publisher,
            code=stream_error.code,
            message=stream_error.message,
            retryable=stream_error.retryable,
        )
        return

    answer = "".join(answer_parts)
    content = parse_envelope_content(answer) or markdown_message_content(answer)
    issues = _check_final_answer(prepared, content, settings)
    if issues:
        logger.info(
            "answer_check run_id=%s issues=%s",
            run_id,
            [issue.code for issue in issues],
        )
    await _finalize_stream_completed(
        run_id=run_id,
        prepared=prepared,
        publisher=publisher,
        answer=answer,
        content=content,
    )


def _check_final_answer(
    prepared: PreparedRun,
    content: dict[str, object],
    settings: Settings,
) -> list[AnswerIssue]:
    """Deterministic answer checks (measurement mode; never mutates content)."""
    issues = check_answer_content(
        content,
        max_list_items=settings.answer_check_max_list_items,
        max_line_chars=settings.answer_check_max_line_chars,
    )
    content_type = content.get("type")
    manifest = get_skill_manifest(prepared.skill_id)
    if (
        manifest is not None
        and manifest.output_types
        and isinstance(content_type, str)
        and content_type not in manifest.output_types
    ):
        issues = [
            *issues,
            AnswerIssue(
                code="type_not_allowed",
                detail=(
                    f"type {content_type} not in skill output_types {list(manifest.output_types)}"
                ),
            ),
        ]
    return issues


async def _finalize_stream_completed(
    *,
    run_id: UUID,
    prepared: PreparedRun,
    publisher: RunEventPublisher,
    answer: str,
    content: dict[str, object] | None = None,
) -> None:
    completed_at = datetime.now(UTC)
    async with async_session_factory() as session, session.begin():
        current_run = await get_run_by_id(session, run_id=run_id)
        if current_run is None:
            return
        if current_run.cancel_requested:
            await _finalize_cancelled_in_session(session, current_run, completed_at)
            cancelled = True
        else:
            await update_assistant_message(
                session,
                message_id=prepared.assistant_message_id,
                user_id=prepared.user_id,
                text=answer,
                status="completed",
                now=completed_at,
                content=content,
            )
            current_run.status = "completed"
            current_run.error_code = None
            current_run.error_message = None
            current_run.completed_at = completed_at
            current_run.updated_at = completed_at
            current_run.lease_owner = None
            current_run.lease_expires_at = None
            cancelled = False
        await session.flush()

    if cancelled:
        await _publish_done(publisher, run_id, prepared.assistant_message_id, "cancelled")
        return
    await _publish_done(publisher, run_id, prepared.assistant_message_id, "completed")


async def _finalize_cancelled_in_session(
    session: AsyncSession,
    run: GenerationRun,
    completed_at: datetime,
) -> None:
    await update_assistant_message(
        session,
        message_id=run.assistant_message_id,
        user_id=run.user_id,
        text="",
        status="cancelled",
        now=completed_at,
    )
    run.status = "cancelled"
    run.completed_at = completed_at
    run.updated_at = completed_at
    run.lease_owner = None
    run.lease_expires_at = None


async def _finalize_stream_cancelled(
    run_id: UUID,
    prepared: PreparedRun,
    publisher: RunEventPublisher,
) -> None:
    completed_at = datetime.now(UTC)
    async with async_session_factory() as session, session.begin():
        current_run = await get_run_by_id(session, run_id=run_id)
        if current_run is not None and current_run.status in ("queued", "streaming"):
            await _finalize_cancelled_in_session(session, current_run, completed_at)
    await _publish_done(publisher, run_id, prepared.assistant_message_id, "cancelled")


async def _fail_run(
    *,
    run_id: UUID,
    prepared: PreparedRun,
    publisher: RunEventPublisher,
    code: str,
    message: str,
    retryable: bool,
) -> None:
    completed_at = datetime.now(UTC)
    fallback_text = f"{message} 你的消息已保存。"
    async with async_session_factory() as session, session.begin():
        await update_assistant_message(
            session,
            message_id=prepared.assistant_message_id,
            user_id=prepared.user_id,
            text=fallback_text,
            status="failed",
            error_code=code,
            now=completed_at,
        )
        await mark_run_terminal(
            session,
            run_id=run_id,
            status="failed",
            error_code=code,
            error_message=message,
            now=completed_at,
        )

    await publisher.publish(
        run_id=run_id,
        event_type="error",
        message_id=prepared.assistant_message_id,
        data={"code": code, "message": message, "retryable": retryable},
    )


async def _publish_done(
    publisher: RunEventPublisher,
    run_id: UUID,
    assistant_message_id: UUID,
    status: str,
) -> None:
    await publisher.publish(
        run_id=run_id,
        event_type="done",
        message_id=assistant_message_id,
        data={
            "status": status,
            "completedAt": datetime.now(UTC).isoformat(),
        },
    )
