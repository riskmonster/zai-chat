from dataclasses import dataclass
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import CredentialCipherError, decrypt_secret
from app.db.models.user_model_config import UserModelConfig
from app.repositories.model_configs import get_model_config
from app.services.llm.providers import get_provider_spec, resolve_api_base, resolve_model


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

    @property
    def model_alias(self) -> str:
        alias = f"{self.provider}/{self.model}"
        return alias[:64]

    @property
    def litellm_model(self) -> str:
        return f"openai/{self.model}"


async def resolve_user_llm_credential(
    session: AsyncSession,
    *,
    user_id: UUID,
) -> UserLlmCredential | None:
    config = await get_model_config(session, user_id=user_id)
    if config is None or not config.is_enabled:
        return None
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
    )
