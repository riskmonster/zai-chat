from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LlmProviderSpec:
    provider_id: str
    name: str
    default_base_url: str | None
    default_model: str | None
    requires_base_url: bool
    docs_url: str


PROVIDER_CATALOG: tuple[LlmProviderSpec, ...] = (
    LlmProviderSpec(
        provider_id="deepseek",
        name="DeepSeek",
        default_base_url="https://api.deepseek.com/v1",
        default_model="deepseek-chat",
        requires_base_url=False,
        docs_url="https://api-docs.deepseek.com",
    ),
    LlmProviderSpec(
        provider_id="qwen",
        name="通义千问",
        default_base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        default_model="qwen-plus",
        requires_base_url=False,
        docs_url="https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope",
    ),
    LlmProviderSpec(
        provider_id="openai",
        name="OpenAI",
        default_base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
        requires_base_url=False,
        docs_url="https://platform.openai.com/docs",
    ),
    LlmProviderSpec(
        provider_id="zhipu",
        name="智谱 GLM",
        default_base_url="https://open.bigmodel.cn/api/paas/v4",
        default_model="glm-4-flash",
        requires_base_url=False,
        docs_url="https://docs.bigmodel.cn",
    ),
    LlmProviderSpec(
        provider_id="moonshot",
        name="Kimi",
        default_base_url="https://api.moonshot.cn/v1",
        default_model="moonshot-v1-8k",
        requires_base_url=False,
        docs_url="https://platform.moonshot.cn/docs",
    ),
    LlmProviderSpec(
        provider_id="fastgpt",
        name="FastGPT",
        default_base_url=None,
        default_model="fastgpt",
        requires_base_url=True,
        docs_url="https://doc.fastgpt.io",
    ),
    LlmProviderSpec(
        provider_id="custom",
        name="自定义",
        default_base_url=None,
        default_model=None,
        requires_base_url=True,
        docs_url="",
    ),
)

_PROVIDER_INDEX = {spec.provider_id: spec for spec in PROVIDER_CATALOG}


def get_provider_spec(provider_id: str) -> LlmProviderSpec | None:
    return _PROVIDER_INDEX.get(provider_id)


def list_provider_specs() -> tuple[LlmProviderSpec, ...]:
    return PROVIDER_CATALOG


def resolve_api_base(spec: LlmProviderSpec, api_base: str | None) -> str:
    base = (api_base or "").strip() or (spec.default_base_url or "")
    return base.rstrip("/")


def resolve_model(spec: LlmProviderSpec, model: str) -> str:
    value = model.strip()
    return value or (spec.default_model or "")
