from dataclasses import dataclass
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import CredentialCipherError, decrypt_secret
from app.db.models.user_model_config import UserModelConfig
from app.repositories.model_configs import get_model_config
from app.services.llm.providers import get_provider_spec, resolve_api_base, resolve_model

KEY_SOURCE_USER = "user"
KEY_SOURCE_PLATFORM = "platform"
KEY_SOURCES = (KEY_SOURCE_USER, KEY_SOURCE_PLATFORM)

PLATFORM_KEY_HINT = "平台托管"


class ModelCredentialError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class UserLlmCredential:
    provider: str
    model: str
    api_base: str
    api_key: str
    key_hint: str
    key_source: str = KEY_SOURCE_USER

    @property
    def model_alias(self) -> str:
        alias = f"{self.provider}/{self.model}"
        return alias[:64]

    @property
    def litellm_model(self) -> str:
        return f"openai/{self.model}"


def platform_credential_available() -> bool:
    settings = get_settings()
    return settings.platform_llm_enabled and bool(
        settings.platform_llm_api_key.get_secret_value().strip()
    )


def platform_default_credential() -> UserLlmCredential | None:
    settings = get_settings()
    api_key = settings.platform_llm_api_key.get_secret_value().strip()
    api_base = settings.platform_llm_base_url.strip()
    model = settings.platform_llm_model.strip()
    if not (settings.platform_llm_enabled and api_key and api_base and model):
        return None
    return UserLlmCredential(
        provider=KEY_SOURCE_PLATFORM,
        model=model,
        api_base=api_base,
        api_key=api_key,
        key_hint=PLATFORM_KEY_HINT,
        key_source=KEY_SOURCE_PLATFORM,
    )


async def resolve_user_llm_credential(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> UserLlmCredential | None:
    config = await get_model_config(session, user_id=user_id)
    if config is None or not config.is_enabled:
        return platform_default_credential()
    return credential_from_config(config)


def credential_from_config(config: UserModelConfig) -> UserLlmCredential:
    spec = get_provider_spec(config.provider)
    if spec is None:
        raise ModelCredentialError("MODEL_PROVIDER_UNKNOWN", "模型供应商配置无效")
    api_base = resolve_api_base(spec, config.api_base)
    if not api_base:
        raise ModelCredentialError("MODEL_BASE_URL_MISSING", "缺少模型服务地址")
    parsed = urlparse(api_base)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ModelCredentialError("MODEL_BASE_URL_INVALID", "模型服务地址必须是合法的 https URL")
    model = resolve_model(spec, config.model)
    if not model:
        raise ModelCredentialError("MODEL_NAME_MISSING", "缺少模型名称")

    if config.key_source == KEY_SOURCE_PLATFORM:
        return _platform_credential(config, api_base=api_base, model=model)

    try:
        api_key = decrypt_secret(config.encrypted_key)
    except CredentialCipherError as error:
        raise ModelCredentialError("MODEL_CREDENTIALS_INVALID", "密钥解密失败") from error
    return UserLlmCredential(
        provider=config.provider,
        model=model,
        api_base=api_base,
        api_key=api_key,
        key_hint=config.key_hint,
        key_source=KEY_SOURCE_USER,
    )


def _platform_credential(
    config: UserModelConfig,
    *,
    api_base: str,
    model: str,
) -> UserLlmCredential:
    settings = get_settings()
    api_key = settings.platform_llm_api_key.get_secret_value()
    if not settings.platform_llm_enabled or not api_key.strip():
        raise ModelCredentialError(
            "MODEL_MANAGED_KEY_UNAVAILABLE",
            "平台模型暂不可用，请配置自己的 API Key",
        )
    platform_base = settings.platform_llm_base_url.strip()
    platform_model = settings.platform_llm_model.strip()
    return UserLlmCredential(
        provider=config.provider,
        model=platform_model or model,
        api_base=platform_base or api_base,
        api_key=api_key,
        key_hint=config.key_hint,
        key_source=KEY_SOURCE_PLATFORM,
    )
