"""Run executor: resolve credentials, dispatch tools, stream the answer."""

import logging
from uuid import UUID

from app.capabilities.llm import (
    LlmChatMessage,
    UserLlmCredential,
    platform_default_credential,
)
from app.capabilities.llm.structured import envelope_output_instruction
from app.capabilities.prompts import (
    SkillManifest,
    find_sub_skill,
    get_global_prompt,
    get_skill_manifest,
    render_skill_prompt,
)
from app.capabilities.tools import ToolContext, ToolRegistry, dispatch_run_tools
from app.capabilities.tools.runtime.rules import RouteConfigError
from app.core.config import Settings, get_settings
from app.core.events import RunEventPublisher
from app.domains.chat.generation.prepare import (
    PreparedRun,
    RunPreparationError,
    prepare_run,
)
from app.domains.chat.generation.run_state import is_cancel_requested, stamp_model_alias
from app.domains.chat.generation.sop import (
    collect_form_for_run,
    form_message_content,
)
from app.domains.chat.generation.stream import (
    fail_run,
    finalize_stream_cancelled,
    finalize_stream_completed,
    stream_llm_answer,
)
from app.domains.chat.schemas.message import (
    markdown_message_content,
    message_content_to_text,
)

logger = logging.getLogger(__name__)


def _follow_up_suggestions(
    manifest: SkillManifest | None,
    sub_skill_id: str | None,
) -> list[str]:
    """Sub-skill ``follow_up_suggestions`` win over the skill-level list."""
    if manifest is None:
        return []
    if sub_skill_id is not None:
        sub = find_sub_skill(manifest, sub_skill_id)
        if sub is not None and sub.ui is not None and sub.ui.follow_up_suggestions:
            return list(sub.ui.follow_up_suggestions)
    return list(manifest.ui.follow_up_suggestions)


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

    # SOP collect steps run before credential resolution: emitting a declared
    # form envelope is deterministic and must not depend on model availability.
    manifest = get_skill_manifest(prepared.skill_id)
    follow_up = _follow_up_suggestions(manifest, prepared.sub_skill_id)
    try:
        collect_form = collect_form_for_run(
            manifest,
            prepared.sub_skill_id,
            tool_ctx,
        )
    except RouteConfigError as error:
        await fail_run(
            run_id=run_id,
            prepared=prepared,
            publisher=publisher,
            code="SKILL_SOP_INVALID",
            message="技能编排配置无效，请联系管理员",
            retryable=False,
        )
        logger.error("skill sop config error run_id=%s: %s", run_id, error)
        return
    if collect_form is not None:
        await publisher.publish(
            run_id=run_id,
            event_type="meta",
            message_id=prepared.assistant_message_id,
            data={
                "messageId": str(prepared.assistant_message_id),
                "modelAlias": "sop",
                "requestId": prepared.request_id,
            },
        )
        await finalize_stream_completed(
            run_id=run_id,
            prepared=prepared,
            publisher=publisher,
            answer=collect_form.title or "请补充信息",
            content=form_message_content(collect_form),
        )
        return

    credential: UserLlmCredential | None = platform_default_credential()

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
        message = "平台模型暂不可用，请稍后再试"
        await stamp_model_alias(run_id, "unconfigured")
        await fail_run(
            run_id=run_id,
            prepared=prepared,
            publisher=publisher,
            code=code,
            message=message,
            retryable=False,
        )
        return

    await stamp_model_alias(prepared.run.id, credential.model_alias)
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

    dispatch = await dispatch_run_tools(
        tool_ctx,
        registry=tools,
        publisher=publisher,
    )
    if await is_cancel_requested(run_id):
        await finalize_stream_cancelled(run_id, prepared, publisher)
        return

    if dispatch.direct_answer is not None:
        # direct: true invoke actions produce a finished answer (e.g. local
        # knowledge-base excerpts) — persist it without an LLM call.
        await stamp_model_alias(run_id, "tool-direct")
        await finalize_stream_completed(
            run_id=run_id,
            prepared=prepared,
            publisher=publisher,
            answer=dispatch.direct_answer,
            content=markdown_message_content(dispatch.direct_answer),
            suggestions=follow_up,
        )
        return

    messages = _build_messages(prepared, dispatch.notes, settings)

    await stream_llm_answer(
        run_id=run_id,
        prepared=prepared,
        credential=credential,
        messages=messages,
        publisher=publisher,
        settings=settings,
        suggestions=follow_up,
    )


def apply_history_budget(
    items: list[tuple[str, str]],
    budget: int,
) -> list[tuple[str, str]]:
    """Keep the newest history entries within ``budget`` total chars.

    Entries are chronological ``(role, text)`` pairs. Walking newest to
    oldest, an entry is kept whole while it fits the remaining budget; the
    newest entry is always kept (head-truncated with a marker when it alone
    exceeds the budget). Returns chronological order.
    """
    kept: list[tuple[str, str]] = []
    remaining = budget
    for role, text in reversed(items):
        if not kept and len(text) > remaining:
            kept.append((role, text[: max(remaining - 1, 0)] + "…"))
            break
        if len(text) > remaining:
            break
        kept.append((role, text))
        remaining -= len(text)
    kept.reverse()
    return kept


def _build_messages(
    prepared: PreparedRun,
    context_notes: list[str],
    settings: Settings,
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
    # 历史行可能含早期落库的空白/退化内容, 注入 prompt 前必须剔除,
    # 否则会诱导模型继续输出空响应, 形成会话级退化循环。
    history_items = [
        (
            "assistant" if history.role == "assistant" else "user",
            text,
        )
        for history in prepared.history
        if (text := message_content_to_text(history.content)).strip()
    ]
    budgeted = apply_history_budget(
        history_items, settings.llm_history_total_chars
    )
    messages.extend(
        LlmChatMessage(role=role, content=text) for role, text in budgeted
    )
    question = prepared.question
    messages.append(LlmChatMessage(role="user", content=question))
    return messages
