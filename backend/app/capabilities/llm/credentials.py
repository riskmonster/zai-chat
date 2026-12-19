from dataclasses import dataclass

from app.core.config import get_settings

KEY_SOURCE_PLATFORM = "platform"

PLATFORM_KEY_HINT = "平台托管"


@dataclass(frozen=True, slots=True)
class UserLlmCredential:
    provider: str
    model: str
    api_base: str
    api_key: str
    key_hint: str
    key_source: str = KEY_SOURCE_PLATFORM

    @property
    def model_alias(self) -> str:
        alias = f"{self.provider}/{self.model}"
        return alias[:64]

    @property
    def litellm_model(self) -> str:
        return f"openai/{self.model}"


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
