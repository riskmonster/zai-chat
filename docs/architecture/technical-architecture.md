# 技术架构

## 产品边界

当前阶段实现微信小程序登录、多会话消息持久化、BYOK（用户自带密钥）模型接入、Context7 文档检索 capability、异步 run 状态机、SSE 事件回放和消息回读。语音、相机、文件和生活方式服务通过 skill/capability 机制预留，尚未接入真实供应商。

## 技术栈

- 前端：Taro 4.3.2、React 18、TypeScript、Sass、Taroify、Zustand。
- 后端：FastAPI、SQLAlchemy 2 Async、asyncpg、Alembic、LiteLLM、Procrastinate。
- 数据库：PostgreSQL，数据库名 `zai-wp-chat`。
- 契约：`docs/api/openapi.yaml` 是 JSON API 事实源，SSE 契约独立维护于 `docs/api/sse-events.md` 与
  `docs/api/sse-event.schema.json`。

## 数据模型

Alembic 是表结构唯一迁移入口。当前共 8 张表：

- `users`：微信 `openid`、隐私授权版本、token 版本和单个 refresh token 哈希。微信 `session_key`
  不入库。
- `conversations`：多会话；`conversation_id = user_id` 的历史数据在迁移中回填为默认会话。
- `messages`：使用 `(user_id, conversation_id, client_message_id)` 唯一约束实现幂等写入。
- `generation_runs`：保存用户消息、助手占位消息、`queued/streaming/completed/cancelled/failed`
  状态、取消标记和稳定错误码。重试创建新 run 并复用原用户消息。
- `run_events`：run 事件溯源表（`meta/delta/tool/usage/done/error`），SSE 以此为唯一事实源。
- `run_dispatch_outbox`：run 派发发件箱，API 进程写入、worker 消费，保证不丢任务。
- `tool_invocations`：capability 工具调用留痕（如 Context7 查询）。
- `user_model_configs`：BYOK 模型配置，每用户一条；API Key 经 AES-256-GCM 信封加密（`v2:`
  前缀密文）落库，接口只回 `keyHint`，永不回传密钥本体。

## 认证

小程序调用 `Taro.login()` 获取一次性 code，FastAPI 调用微信 `jscode2session` 换取 `openid`。Access
token 使用短期 JWT；refresh token 使用高熵随机值，数据库只保存 SHA-256。退出登录时递增
`token_version`，使旧 access token 立即失效。

`WX_API_BASE_URL` 默认指向微信官方接口。本地和 CI 可切换到
`backend/tools/mock_wechat_server.py`，生产环境不得配置成 HTTP 本地地址。

所有查询必须带 JWT 中的 `user_id`，客户端不得提交 `userId`。

## 模型接入（BYOK）

- 供应商目录由后端下发：`GET /api/v1/llm/providers` 返回各供应商的默认 `baseUrl`/`model`/
  `requiresBaseUrl`，前端不硬编码供应商列表。
- 用户在「我的 → 模型设置」填写供应商、模型、可选 `apiBase` 和 API Key；保存走
  `PUT /api/v1/me/model-config`（`apiKey` 缺省表示保留原 key），`DELETE` 清除， `POST /verify`
  做连通性探测。
- 加密：`backend/app/core/crypto.py` 实现 AES-256-GCM 版本化信封加密，主密钥来自
  `MODEL_CREDENTIALS_KEY`，缺失时 fail-closed；`MODEL_CREDENTIALS_PREVIOUS_KEYS` 支持零停机轮换。
- 调用：worker 进程按用户配置解密密钥，经 LiteLLM `acompletion(stream=True)` 逐请求传入
  `model/api_base/api_key`（`openai/` 前缀覆盖 OpenAI 兼容端点，含 FastGPT `detail=false`
  模式）。未配置时 run 以 `MODEL_NOT_CONFIGURED` 失败，前端引导去设置页。
- 错误码：`MODEL_AUTH_FAILED`、`MODEL_UNAVAILABLE`、`MODEL_RATE_LIMITED` 等映射到前端
  `chat-error-messages.ts` 文案。

## 异步执行与 SSE

- API 进程：REST 端点 + `run_dispatch_outbox` 写入 + SSE 订阅。
- Worker 进程（`backend/app/worker.py`，Procrastinate）：消费 outbox → `execute_run` →
  capability 路由（skillId → context7 等）→ LLM 流式 → `append_run_event`（同事务
  `pg_notify`）→ 落库助手消息 → `done/error`。
- SSE 端点：DB `run_events` 为唯一事实源；asyncpg `LISTEN run_events`
  仅作唤醒，丢通知只损失延迟；周期 re-query 兜底；支持 `after`/`Last-Event-ID` 续传与 heartbeat。
- capability
  registry（`backend/app/capabilities/`）是模块化扩展点：新增能力 = 新 capability 文件 + 注册 +（如需）新表，不改 run/SSE/认证主链路。

## 接口分层

- 普通 JSON 接口统一使用 `/api/v1` 和 envelope。
- `/api/v1/conversations` 提供会话列表/创建/重命名/删除；`/{conversationId}/messages`
  立即持久化用户消息、助手占位消息和 queued run，不等待模型网络请求。
- `/api/v1/runs/{runId}` 提供权威 run 状态；`/events` 使用 SSE 回放
  `meta/delta/tool/usage/ done/error`；`/cancel` 和 `/retry` 分别处理用户停止与失败重试。
- `/api/v1/messages` 作为兼容入口保留。
- `/api/v1/llm/providers` 与 `/api/v1/me/model-config*` 提供 BYOK 配置面。
- `/api/v1/health/tools` 聚合探活 `config/tools/*.yaml` 声明的全部已启用工具，供发布前置检查使用。

## 前端编排

- 页面只组合 feature public API 和 shared UI。
- `View + use同名Hook + Model` 保持三层结构。
- 网络调用进入 auth/chat/model-config application 层，Store 不执行网络副作用。
- 默认会话发送后立即进入 `queued`，通过 SSE 更新助手占位消息；SSE 断线按 `after`
  序号自动重连，超限降级 `GET /runs/{runId}` 轮询。
- 聊天输入区提供固定的“衣 / 食 / 住 / 行”四个 Skill 入口，配置集中在
  `src/features/chat/model/chat-skills.ts`；`skillId` 随消息/run 请求贯通到后端做 capability 路由。
- 模型设置页 `src/pages/me/model-settings` 走 `model-config`
  feature 三层结构：供应商 Picker、模型/baseUrl 输入、API Key 只写不读（已配置显示
  `keyHint`）、保存/验证/清除。
- `build:weapp` 产出 DevTools 可运行包；正式发布必须使用 `build:weapp:release`，并配置 HTTPS
  API 域名。
- `scripts/release/`
  负责发布环境校验、正式构建、制品清单、预览和开发版上传；体验版、提审和发布继续在公众平台人工执行，详见
  `docs/release/wechat-release.md`。

## 运维与安全

- 微信 AppSecret、JWT 密钥、数据库密码和 `MODEL_CREDENTIALS_KEY` 只进入后端环境变量。
- 用户 API Key 加密落库、只写不读；日志不得输出 Authorization、code、refresh
  token、openid、消息正文或任何 `apiKey`/`encrypted_key` 字段。
- Context7 使用进程级共享 `httpx.AsyncClient`、连接池、并发信号量、有限重试、`Retry-After`
  和短 TTL 缓存；请求走稳定可用的官方 MCP 主机，并通过 `resolve-library-id → query-docs`
  两步检索；健康探针绕过缓存。
- 前端环境变量统一走 `src/shared/config/environment.ts`，缺失即抛错，不允许硬编码兜底。
- Alembic 是表结构唯一迁移入口，禁止通过数据库管理 UI 手工维护表结构。
