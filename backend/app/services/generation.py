import logging
import os
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.context7 import (
    CONTEXT7_SKILL,
    DEFAULT_SKILL_ID,
    get_skill_manifest,
)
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
from app.repositories.runs import (
    claim_run_for_execution,
    create_run,
    get_latest_run_for_user_message,
    get_run_by_id,
    get_run_for_user,
    mark_run_terminal,
    request_run_cancel,
)
from app.repositories.tool_invocations import (
    finish_tool_invocation,
    start_tool_invocation,
)
from app.services.content_security import check_message_content
from app.services.context7 import Context7Client, Context7UnavailableError
from app.services.llm import (
    LlmChatMessage,
    LlmError,
    ModelCredentialError,
    UserLlmCredential,
    resolve_user_llm_credential,
    stream_chat_completion,
)
from app.services.message import (
    persist_assistant_message,
    persist_message,
    require_conversation,
)
from app.services.run_events import RunEventPublisher

logger = logging.getLogger(__name__)

CANCEL_CHECK_INTERVAL_SECONDS = 1.0
DELTA_FLUSH_INTERVAL_SECONDS = 0.15
DELTA_FLUSH_CHARS = 80
SYSTEM_PROMPT = "你是一个乐于助人的 AI 助手，用简洁、准确的中文回答用户问题。"


async def create_generation_run(
    session: AsyncSession,
    *,
    user_id: UUID,
    openid: str,
    conversation_id: UUID,
    client_message_id: UUID,
    text: str,
    skill_id: str | None,
    request_id: str,
) -> tuple[GenerationRun, Message, UUID, bool]:
    await require_conversation(session, conversation_id=conversation_id, user_id=user_id)
    manifest = get_skill_manifest(skill_id)
    if manifest is None:
        raise ApiError(400, "SKILL_UNKNOWN", "未知的技能")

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
    await session.flush()
    return run, user_message, assistant_message.id, True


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
            question=user_message.content.get("text", ""),
            history=history,
            user_id=run.user_id,
            conversation_id=run.conversation_id,
            assistant_message_id=run.assistant_message_id,
            request_id=run.request_id,
            skill_id=run.skill_id or DEFAULT_SKILL_ID,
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
    context7_client: Context7Client,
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

    context_note: str | None = None
    if prepared.skill_id == CONTEXT7_SKILL.skill_id:
        context_note = await _run_context7_tool(
            run_id=run_id,
            prepared=prepared,
            question=prepared.question,
            request_id=prepared.request_id,
            context7_client=context7_client,
            publisher=publisher,
        )
        if await _is_cancel_requested(run_id):
            await _finalize_stream_cancelled(run_id, prepared, publisher)
            return

    messages = _build_messages(prepared, context_note)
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


async def _run_context7_tool(
    *,
    run_id: UUID,
    prepared: PreparedRun,
    question: str,
    request_id: str,
    context7_client: Context7Client,
    publisher: RunEventPublisher,
) -> str | None:
    started = time.monotonic()
    async with async_session_factory() as session, session.begin():
        invocation = await start_tool_invocation(
            session,
            run_id=run_id,
            tool_name="context7.query_docs",
            arguments={"query": question},
        )
    try:
        answer = await context7_client.answer(question, request_id)
    except Context7UnavailableError as error:
        duration_ms = max(0, round((time.monotonic() - started) * 1000))
        async with async_session_factory() as session, session.begin():
            await finish_tool_invocation(
                invocation,
                status="failed",
                result_summary={},
                duration_ms=duration_ms,
                error_code=error.code,
            )
        await publisher.publish(
            run_id=run_id,
            event_type="tool",
            message_id=prepared.assistant_message_id,
            data={
                "tool": CONTEXT7_SKILL.skill_id,
                "status": "failed",
                "code": error.code,
            },
        )
        return "文档检索服务暂时不可用，以下回答不包含最新文档依据。"
    except Exception:
        logger.exception("context7 tool failed run_id=%s", run_id)
        duration_ms = max(0, round((time.monotonic() - started) * 1000))
        async with async_session_factory() as session, session.begin():
            await finish_tool_invocation(
                invocation,
                status="failed",
                result_summary={},
                duration_ms=duration_ms,
                error_code="CONTEXT7_INTERNAL_ERROR",
            )
        await publisher.publish(
            run_id=run_id,
            event_type="tool",
            message_id=prepared.assistant_message_id,
            data={"tool": CONTEXT7_SKILL.skill_id, "status": "failed"},
        )
        return "文档检索失败，以下回答不包含最新文档依据。"

    duration_ms = max(0, round((time.monotonic() - started) * 1000))
    async with async_session_factory() as session, session.begin():
        await finish_tool_invocation(
            invocation,
            status="succeeded",
            result_summary={"chars": len(answer)},
            duration_ms=duration_ms,
        )
    await publisher.publish(
        run_id=run_id,
        event_type="tool",
        message_id=prepared.assistant_message_id,
        data={"tool": CONTEXT7_SKILL.skill_id, "status": "succeeded"},
    )
    return f"以下是相关技术文档摘录，请据此回答：\n\n{answer}"


def _build_messages(
    prepared: PreparedRun,
    context_note: str | None,
) -> list[LlmChatMessage]:
    manifest = get_skill_manifest(prepared.skill_id)
    system_content = SYSTEM_PROMPT
    if manifest is not None and manifest.prompt_directive:
        system_content += f" {manifest.prompt_directive}"
    if prepared.skill_id == CONTEXT7_SKILL.skill_id:
        system_content += " 回答应优先依据提供的文档摘录，并注明来源。"
    if context_note:
        system_content += f"\n\n{context_note}"
    messages = [LlmChatMessage(role="system", content=system_content)]
    for history in prepared.history:
        role = "assistant" if history.role == "assistant" else "user"
        text = history.content.get("text", "")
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
    pending_delta = ""
    last_flush = time.monotonic()
    last_cancel_check = time.monotonic()
    cancelled = False
    stream_error: LlmError | None = None

    try:
        stream = stream_chat_completion(
            credential,
            messages,
            max_tokens=settings.llm_max_tokens,
            timeout_seconds=settings.llm_request_timeout_seconds,
        )
        async for chunk in stream:
            now = time.monotonic()
            if now - last_cancel_check >= CANCEL_CHECK_INTERVAL_SECONDS:
                last_cancel_check = now
                if await _is_cancel_requested(run_id):
                    cancelled = True
                    break
            if chunk.text:
                answer_parts.append(chunk.text)
                pending_delta += chunk.text
                if (
                    len(pending_delta) >= DELTA_FLUSH_CHARS
                    or now - last_flush >= DELTA_FLUSH_INTERVAL_SECONDS
                ):
                    await _flush_delta(
                        publisher,
                        run_id,
                        prepared.assistant_message_id,
                        pending_delta,
                    )
                    pending_delta = ""
                    last_flush = now
            if chunk.usage:
                if pending_delta:
                    await _flush_delta(
                        publisher,
                        run_id,
                        prepared.assistant_message_id,
                        pending_delta,
                    )
                    pending_delta = ""
                    last_flush = now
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

    if pending_delta:
        await _flush_delta(
            publisher,
            run_id,
            prepared.assistant_message_id,
            pending_delta,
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

    await _finalize_stream_completed(
        run_id=run_id,
        prepared=prepared,
        publisher=publisher,
        answer="".join(answer_parts),
    )


async def _flush_delta(
    publisher: RunEventPublisher,
    run_id: UUID,
    assistant_message_id: UUID,
    text: str,
) -> None:
    await publisher.publish(
        run_id=run_id,
        event_type="delta",
        message_id=assistant_message_id,
        data={"text": text},
    )


async def _finalize_stream_completed(
    *,
    run_id: UUID,
    prepared: PreparedRun,
    publisher: RunEventPublisher,
    answer: str,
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
