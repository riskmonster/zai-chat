"""LLM streaming pipeline: delta publishing, retries and run finalization."""

import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.llm import LlmChatMessage, LlmError, UserLlmCredential, stream_chat_completion
from app.capabilities.llm.answer_check import AnswerIssue, check_answer_content
from app.capabilities.llm.envelope_stream import EnvelopeDeltaExtractor
from app.capabilities.llm.structured import (
    ENVELOPE_RESPONSE_FORMAT,
    markdown_message_content,
    parse_envelope_content,
)
from app.capabilities.prompts import get_skill_manifest
from app.core.config import Settings
from app.core.events import RunEventPublisher
from app.db.models.generation_run import GenerationRun
from app.db.session import async_session_factory
from app.domains.chat.generation.prepare import PreparedRun
from app.domains.chat.generation.run_state import is_cancel_requested
from app.repositories.chat.messages import update_assistant_message
from app.repositories.chat.runs import get_run_by_id, mark_run_terminal

logger = logging.getLogger(__name__)

CANCEL_CHECK_INTERVAL_SECONDS = 1.0
LLM_EMPTY_ANSWER_ATTEMPTS = 2
DELTA_FLUSH_MIN_CHARS = 24
DELTA_FLUSH_INTERVAL_SECONDS = 0.4


async def stream_llm_answer(
    *,
    run_id: UUID,
    prepared: PreparedRun,
    credential: UserLlmCredential,
    messages: list[LlmChatMessage],
    publisher: RunEventPublisher,
    settings: Settings,
    suggestions: list[str] | None = None,
) -> None:
    for _attempt in range(LLM_EMPTY_ANSWER_ATTEMPTS):
        outcome = await _collect_llm_stream(
            run_id=run_id,
            prepared=prepared,
            credential=credential,
            messages=messages,
            publisher=publisher,
            settings=settings,
        )
        if outcome.cancelled:
            await finalize_stream_cancelled(run_id, prepared, publisher)
            return
        if outcome.error is not None:
            await fail_run(
                run_id=run_id,
                prepared=prepared,
                publisher=publisher,
                code=outcome.error.code,
                message=outcome.error.message,
                retryable=outcome.error.retryable,
            )
            return
        answer = outcome.answer
        # 模型偶发返回纯空白补全(尤其多轮历史下); 空白绝不落库为
        # completed, 否则会污染后续历史并诱发会话级退化, 重试一次后仍空
        # 则按可重试错误失败。
        if answer.strip():
            break
    else:
        await fail_run(
            run_id=run_id,
            prepared=prepared,
            publisher=publisher,
            code="MODEL_EMPTY_RESPONSE",
            message="模型未返回有效内容，请重试",
            retryable=True,
        )
        return

    content = parse_envelope_content(answer) or markdown_message_content(answer)
    issues = check_final_answer(prepared, content, settings)
    if issues:
        logger.info(
            "answer_check run_id=%s issues=%s",
            run_id,
            [issue.code for issue in issues],
        )
    await finalize_stream_completed(
        run_id=run_id,
        prepared=prepared,
        publisher=publisher,
        answer=answer,
        content=content,
        suggestions=suggestions,
    )


@dataclass(frozen=True, slots=True)
class _LlmStreamOutcome:
    answer: str
    cancelled: bool = False
    error: LlmError | None = None


async def _collect_llm_stream(
    *,
    run_id: UUID,
    prepared: PreparedRun,
    credential: UserLlmCredential,
    messages: list[LlmChatMessage],
    publisher: RunEventPublisher,
    settings: Settings,
) -> _LlmStreamOutcome:
    answer_parts: list[str] = []
    raw_text = ""
    extractor = EnvelopeDeltaExtractor()
    pending_delta = ""
    last_delta_flush = time.monotonic()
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
                if await is_cancel_requested(run_id):
                    cancelled = True
                    break
            if chunk.text:
                # Structured payloads are validated only after the stream
                # completes; raw JSON deltas are never forwarded. Display
                # text is extracted incrementally for markdown envelopes.
                answer_parts.append(chunk.text)
                raw_text += chunk.text
                pending_delta += extractor.feed(raw_text)
                if pending_delta and (
                    len(pending_delta) >= DELTA_FLUSH_MIN_CHARS
                    or now - last_delta_flush >= DELTA_FLUSH_INTERVAL_SECONDS
                ):
                    await publish_delta(
                        publisher,
                        run_id,
                        prepared.assistant_message_id,
                        pending_delta,
                    )
                    pending_delta = ""
                    last_delta_flush = now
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
        return _LlmStreamOutcome(answer="", cancelled=True)
    if stream_error is not None:
        return _LlmStreamOutcome(answer="", error=stream_error)
    if pending_delta:
        await publish_delta(
            publisher,
            run_id,
            prepared.assistant_message_id,
            pending_delta,
        )
    return _LlmStreamOutcome(answer="".join(answer_parts))


async def publish_delta(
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


def check_final_answer(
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


async def finalize_stream_completed(
    *,
    run_id: UUID,
    prepared: PreparedRun,
    publisher: RunEventPublisher,
    answer: str,
    content: dict[str, object] | None = None,
    suggestions: list[str] | None = None,
) -> None:
    completed_at = datetime.now(UTC)
    persisted_content = content
    if (
        suggestions
        and persisted_content is not None
        and persisted_content.get("type") != "form"
    ):
        persisted_content = {**persisted_content, "suggestions": list(suggestions)}
    async with async_session_factory() as session, session.begin():
        current_run = await get_run_by_id(session, run_id=run_id)
        if current_run is None:
            return
        if current_run.cancel_requested:
            await finalize_cancelled_in_session(session, current_run, completed_at)
            cancelled = True
        else:
            await update_assistant_message(
                session,
                message_id=prepared.assistant_message_id,
                user_id=prepared.user_id,
                text=answer,
                status="completed",
                now=completed_at,
                content=persisted_content,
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
        await publish_done(publisher, run_id, prepared.assistant_message_id, "cancelled")
        return
    await publish_done(
        publisher,
        run_id,
        prepared.assistant_message_id,
        "completed",
        suggestions=suggestions,
    )


async def finalize_cancelled_in_session(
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


async def finalize_stream_cancelled(
    run_id: UUID,
    prepared: PreparedRun,
    publisher: RunEventPublisher,
) -> None:
    completed_at = datetime.now(UTC)
    async with async_session_factory() as session, session.begin():
        current_run = await get_run_by_id(session, run_id=run_id)
        if current_run is not None and current_run.status in ("queued", "streaming"):
            await finalize_cancelled_in_session(session, current_run, completed_at)
    await publish_done(publisher, run_id, prepared.assistant_message_id, "cancelled")


async def fail_run(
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


async def publish_done(
    publisher: RunEventPublisher,
    run_id: UUID,
    assistant_message_id: UUID,
    status: str,
    *,
    suggestions: list[str] | None = None,
) -> None:
    data: dict[str, object] = {
        "status": status,
        "completedAt": datetime.now(UTC).isoformat(),
    }
    if status == "completed" and suggestions:
        data["suggestions"] = list(suggestions)
    await publisher.publish(
        run_id=run_id,
        event_type="done",
        message_id=assistant_message_id,
        data=data,
    )
