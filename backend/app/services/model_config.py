import time
from collections import deque
from dataclasses import dataclass
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import encrypt_secret
from app.core.errors import ApiError
from app.db.models.user_model_config import UserModelConfig
from app.repositories.model_configs import (
    delete_model_config,
    get_model_config,
    update_model_config_fields,
    upsert_model_config,
)
from app.services.llm import (
    KEY_SOURCE_PLATFORM,
    KEY_SOURCE_USER,
    PLATFORM_KEY_HINT,
    LlmError,
    ModelCredentialError,
    credential_from_config,
    get_provider_spec,
    platform_credential_available,
    resolve_model,
    verify_credential,
)


@dataclass(frozen=True, slots=True)
class VerifyResult:
    ok: bool
    code: str | None = None


_verify_hits: dict[UUID, deque[float]] = {}


def check_verify_rate_limit(user_id: UUID) -> None:
    settings = get_settings()
    limit = settings.llm_verify_rate_limit_per_minute
    now = time.monotonic()
    hits = _verify_hits.setdefault(user_id, deque())
    while hits and now - hits[0] > 60.0:
        hits.popleft()
    if len(hits) >= limit:
        retry_after = max(1, int(60 - (now - hits[0])))
        raise ApiError(
            429,
            "RATE_LIMITED",
            "操作过于频繁，请稍后重试",
            headers={"Retry-After": str(retry_after)},
        )
    hits.append(now)


def validate_provider_fields(
    *,
    provider: str,
    model: str,
    api_base: str | None,
) -> tuple[str, str, str | None]:
    spec = get_provider_spec(provider)
    if spec is None:
        raise ApiError(400, "MODEL_PROVIDER_UNKNOWN", "不支持的模型供应商")
    resolved_model = resolve_model(spec, model)
    if not resolved_model:
        raise ApiError(400, "MODEL_NAME_MISSING", "缺少模型名称")
    normalized_base = (api_base or "").strip() or None
    if normalized_base is not None:
        parsed = urlparse(normalized_base)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ApiError(400, "MODEL_BASE_URL_INVALID", "模型服务地址必须是合法的 https URL")
    if spec.requires_base_url and normalized_base is None and spec.default_base_url is None:
        raise ApiError(400, "MODEL_BASE_URL_MISSING", "该供应商需要填写服务地址")
    return provider, resolved_model, normalized_base


async def save_model_config(
    session: AsyncSession,
    *,
    user_id: UUID,
    provider: str,
    model: str,
    api_base: str | None,
    api_key: str | None,
    use_managed_key: bool = False,
) -> UserModelConfig:
    provider, resolved_model, normalized_base = validate_provider_fields(
        provider=provider,
        model=model,
        api_base=api_base,
    )
    spec = get_provider_spec(provider)
    assert spec is not None
    existing = await get_model_config(session, user_id=user_id)
    key = (api_key or "").strip() or None
    if use_managed_key and key is not None:
        raise ApiError(
            400,
            "MODEL_CONFIG_CONFLICT",
            "平台托管与自有密钥只能选择一种",
        )
    if key is not None and len(key) > 512:
        raise ApiError(400, "MODEL_API_KEY_INVALID", "API Key 长度无效")

    if use_managed_key:
        if not spec.managed_key or not platform_credential_available():
            raise ApiError(
                503,
                "MODEL_MANAGED_KEY_UNAVAILABLE",
                "该供应商暂不支持平台托管模型，请配置自己的 API Key",
            )
        return await upsert_model_config(
            session,
            user_id=user_id,
            provider=provider,
            model=resolved_model,
            api_base=normalized_base,
            encrypted_key="",
            key_hint=PLATFORM_KEY_HINT,
            key_source=KEY_SOURCE_PLATFORM,
            is_enabled=True,
        )

    if key is None and existing is not None and existing.key_source == KEY_SOURCE_PLATFORM:
        raise ApiError(
            400,
            "MODEL_API_KEY_REQUIRED",
            "切换为自有密钥需要填写 API Key",
        )
    if key is None and existing is None:
        raise ApiError(400, "MODEL_API_KEY_REQUIRED", "首次配置需要填写 API Key")

    if key is not None:
        encrypted_key = encrypt_secret(key)
        key_hint = key[-4:]
        key_source = KEY_SOURCE_USER
    else:
        assert existing is not None
        encrypted_key = existing.encrypted_key
        key_hint = existing.key_hint
        key_source = existing.key_source

    return await upsert_model_config(
        session,
        user_id=user_id,
        provider=provider,
        model=resolved_model,
        api_base=normalized_base,
        encrypted_key=encrypted_key,
        key_hint=key_hint,
        key_source=key_source,
        is_enabled=True,
    )


async def remove_model_config(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> bool:
    config = await get_model_config(session, user_id=user_id)
    if config is None:
        return False
    await delete_model_config(session, config=config)
    return True


async def verify_saved_model_config(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> VerifyResult:
    config = await get_model_config(session, user_id=user_id)
    if config is None or not config.is_enabled:
        return VerifyResult(ok=False, code="MODEL_NOT_CONFIGURED")
    try:
        credential = credential_from_config(config)
    except ModelCredentialError as error:
        return VerifyResult(ok=False, code=error.code)
    settings = get_settings()
    try:
        await verify_credential(
            credential,
            timeout_seconds=settings.llm_verify_timeout_seconds,
        )
    except LlmError as error:
        return VerifyResult(ok=False, code=error.code)
    return VerifyResult(ok=True)


async def update_model_config_enabled(
    session: AsyncSession,
    *,
    user_id: UUID,
    is_enabled: bool,
) -> UserModelConfig | None:
    config = await get_model_config(session, user_id=user_id)
    if config is None:
        return None
    return await update_model_config_fields(session, config=config, is_enabled=is_enabled)
