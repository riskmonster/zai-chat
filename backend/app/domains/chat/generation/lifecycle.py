"""Run lifecycle: create, retry and cancel generation runs."""

from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from sqlalchemy.ext.asyncio import AsyncSession

from app.capabilities.llm import KEY_SOURCE_PLATFORM, platform_default_credential
from app.capabilities.prompts import (
    SkillManifest,
    SkillParamsError,
    SkillSubSkill,
    find_sub_skill,
    get_skill_manifest,
    merge_skill_params,
    validate_skill_params,
)
from app.core.config import get_settings
from app.core.errors import ApiError
from app.db.models.generation_run import GenerationRun
from app.db.models.message import Message
from app.domains.chat.content_security import check_message_content
from app.domains.chat.message import (
    persist_assistant_message,
    persist_message,
    require_conversation,
)
from app.domains.chat.skill_context import normalize_skill_context
from app.repositories.chat.messages import update_assistant_message
from app.repositories.chat.runs import (
    count_user_runs_since,
    create_run,
    get_latest_run_for_user_message,
    get_run_for_user,
    request_run_cancel,
)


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
    conversation = await require_conversation(
        session,
        conversation_id=conversation_id,
        user_id=user_id,
    )
    # 会话维度继承技能上下文: 未显式携带 skillId 的消息沿用会话已绑定的
    # skill/sub_skill, 避免历史会话重开后退回默认技能; 显式携带时以本次为准。
    explicit_skill_id = skill_id
    explicit_sub_skill_id = sub_skill_id
    raw_effective_skill_id = (
        explicit_skill_id if explicit_skill_id is not None else conversation.skill_id
    )
    raw_effective_sub_skill_id = (
        explicit_sub_skill_id
        if explicit_sub_skill_id is not None
        else (conversation.sub_skill_id if explicit_skill_id is None else None)
    )
    normalized = normalize_skill_context(
        raw_effective_skill_id,
        raw_effective_sub_skill_id,
    )
    manifest = get_skill_manifest(normalized.skill_id)
    if manifest is None:
        raise ApiError(400, "SKILL_UNKNOWN", "未知的技能")

    effective_sub_skill_id = normalized.sub_skill_id
    sub_skill = find_sub_skill(manifest, effective_sub_skill_id)
    if effective_sub_skill_id is not None and sub_skill is None:
        raise ApiError(400, "SKILL_SUB_UNKNOWN", "未知的技能子类")

    # 沙箱语义: 会话已绑定技能时, 显式切换 skill/sub_skill 视为进入新沙箱,
    # 已收敛的参数不再沿用, 防止跨技能/跨子域参数串扰。
    binding_changed = conversation.skill_id is not None and (
        conversation.skill_id != manifest.skill_id
        or conversation.sub_skill_id != (sub_skill.sub_skill_id if sub_skill is not None else None)
    )
    accumulated_params: dict[str, object] = (
        {}
        if binding_changed or conversation.skill_params is None
        else dict(conversation.skill_params)
    )
    if not normalized.is_migrated:
        accumulated_params.update(params or {})
    effective_params = merge_skill_params(
        manifest,
        sub_skill=sub_skill,
        params=accumulated_params,
    )
    try:
        validate_skill_params(manifest, effective_params)
    except SkillParamsError as error:
        raise ApiError(400, "SKILL_PARAMS_INVALID", "技能参数不合法") from error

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
    conversation.skill_id = manifest.skill_id
    conversation.sub_skill_id = run.sub_skill_id
    conversation.skill_params = effective_params or None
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
            "今日平台模型额度已用完，请明天再试",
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

    normalized = normalize_skill_context(source_run.skill_id, source_run.sub_skill_id)
    migrated_manifest: SkillManifest | None = None
    migrated_sub_skill: SkillSubSkill | None = None
    if normalized.is_migrated:
        migrated_manifest = get_skill_manifest(normalized.skill_id)
        if migrated_manifest is None:
            raise ApiError(400, "SKILL_UNKNOWN", "未知的技能")
        migrated_sub_skill = find_sub_skill(migrated_manifest, normalized.sub_skill_id)
        if normalized.sub_skill_id is not None and migrated_sub_skill is None:
            raise ApiError(400, "SKILL_SUB_UNKNOWN", "未知的技能子类")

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
    if migrated_manifest is not None:
        run.skill_id = migrated_manifest.skill_id
        run.skill_version = migrated_manifest.version
        run.manifest_digest = migrated_manifest.manifest_digest
        run.sub_skill_id = (
            migrated_sub_skill.sub_skill_id if migrated_sub_skill is not None else None
        )
        run.skill_params = None
    else:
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
