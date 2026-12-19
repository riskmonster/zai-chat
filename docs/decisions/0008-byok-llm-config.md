# ADR-0008：BYOK 模型配置与 LiteLLM 逐请求凭据

## 状态

已废弃（superseded，2026-12）：BYOK 模型配置链路已整体移除，模型凭据统一由平台托管（`PLATFORM_LLM_*`）。本文保留作历史决策记录。

## 背景

产品需要让用户在前端「我的 → 模型设置」自行选择模型供应商并填入 API
Key（BYOK），后端按用户路由到对应模型；同时后端将持续新增模块化能力（capability）。

## 决策

1. **BYOK 存储**：新增 `user_model_configs` 表（每用户一条），API
   Key 经 AES-256-GCM 版本化信封加密（`v2:` 前缀）落库；接口只回 `keyHint`，永不回传密钥本体。主密钥
   `MODEL_CREDENTIALS_KEY` 缺失时 fail-closed，`MODEL_CREDENTIALS_PREVIOUS_KEYS` 支持轮换。
2. **供应商目录下发**：`GET /api/v1/llm/providers`
   由后端返回供应商目录，前端零硬编码，新增供应商不发版前端。
3. **调用方式**：LiteLLM `acompletion` 逐请求传入
   `model/api_base/api_key`，不使用 Router/Proxy——BYOK 凭据按用户动态变化，无静态 `model_list`
   可言。 `openai/` 前缀覆盖全部 OpenAI 兼容端点（DeepSeek/Qwen/GLM/Kimi/FastGPT/自定义）。
4. **错误语义**：凭据缺失 → `MODEL_NOT_CONFIGURED`；鉴权失败 → `MODEL_AUTH_FAILED`；供应商异常 →
   `MODEL_UNAVAILABLE`/`MODEL_RATE_LIMITED`，前端统一文案映射并引导设置页。
5. **模块化预留**：capability registry（`backend/app/capabilities/`）+ `tool_invocations`
   留痕承载未来模块；新能力不触碰 run/SSE/认证主链路。

## 备选方案

- **LiteLLM
  Router + 静态 model_list**：适合平台持 key 的多渠道路由；BYOK 场景每请求凭据不同，Router 无收益，且多一份配置面。否决。
- **LiteLLM
  Proxy 独立服务**：多一份运维面；等需要 spend 看板/虚拟 key 时再升级，届时只改调用方式不改架构。
- **浏览器/小程序直连供应商**：密钥暴露在客户端，不可接受。否决。

## 影响

- 净新增依赖：`litellm`、`cryptography`。
- 平台不承担模型成本，`usage_daily` 仅作用户侧统计。
- `verify` 端点需限流防探测刷量。
