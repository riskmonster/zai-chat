from app.schemas.common import CamelModel


class LlmProviderOut(CamelModel):
    provider: str
    name: str
    default_base_url: str | None = None
    default_model: str | None = None
    requires_base_url: bool
    docs_url: str


class LlmProviderListOut(CamelModel):
    items: list[LlmProviderOut]


class ModelConfigOut(CamelModel):
    provider: str
    model: str
    api_base: str | None = None
    key_hint: str
    has_api_key: bool = True
    is_enabled: bool


class UpsertModelConfigRequest(CamelModel):
    provider: str
    model: str
    api_base: str | None = None
    api_key: str | None = None


class VerifyModelConfigOut(CamelModel):
    ok: bool
    code: str | None = None
