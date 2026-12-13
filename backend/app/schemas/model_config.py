from typing import Literal

from app.schemas.common import CamelModel


class LlmProviderOut(CamelModel):
    provider: str
    name: str
    default_base_url: str | None = None
    default_model: str | None = None
    requires_base_url: bool
    managed_key_available: bool
    docs_url: str


class LlmProviderListOut(CamelModel):
    items: list[LlmProviderOut]


class ModelConfigOut(CamelModel):
    provider: str
    model: str
    api_base: str | None = None
    key_hint: str
    key_source: Literal["user", "platform"]
    has_api_key: bool = True
    is_enabled: bool


class UpsertModelConfigRequest(CamelModel):
    provider: str
    model: str
    api_base: str | None = None
    api_key: str | None = None
    use_managed_key: bool = False


class VerifyModelConfigOut(CamelModel):
    ok: bool
    code: str | None = None
