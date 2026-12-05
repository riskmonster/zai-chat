# 技术架构

## 产品边界

当前阶段实现微信小程序登录、默认会话消息持久化、Context7 文档检索、异步 run 状态机、SSE 事件回放和消息回读。原生多会话表、通用模型路由和分布式事件总线仍保留为后续能力。

## 技术栈

- 前端：Taro 4.3.2、React 18、TypeScript、Sass、Taroify、Zustand。
- 后端：FastAPI、SQLAlchemy 2 Async、asyncpg、Alembic。
- 数据库：PostgreSQL，数据库名 `zai-wp-chat`。
- 契约：`docs/api/openapi.yaml` 是 JSON API 事实源，SSE 契约独立维护。

## 数据模型

当前创建 `users`、`messages` 和 `generation_runs` 三张业务表。表名使用复数，避免 PostgreSQL 的
`user` 关键字。默认令 `messages.conversation_id = users.id`，未来引入 `conversations`
表时可直接以该 ID 补建默认会话。

`users` 保存微信 `openid`、隐私授权版本、token 版本和单个 refresh token 哈希。`messages` 使用
`(user_id, conversation_id, client_message_id)` 唯一约束实现幂等写入。微信 `session_key` 不入库。

`generation_runs` 保存用户消息、助手占位消息、`queued/streaming/completed/cancelled/failed`
状态、取消标记和稳定错误码。重试会创建新 run，并复用原用户消息，避免重复提交问题。

## 认证

小程序调用 `Taro.login()` 获取一次性 code，FastAPI 调用微信 `jscode2session` 换取 `openid`。Access
token 使用短期 JWT；refresh token 使用高熵随机值，数据库只保存 SHA-256。退出登录时递增
`token_version`，使旧 access token 立即失效。

`WX_API_BASE_URL` 默认指向微信官方接口。本地和 CI 可切换到
`backend/tools/mock_wechat_server.py`，生产环境不得配置成 HTTP 本地地址。

所有消息查询必须带 JWT 中的 `user_id`。默认会话 ID 由服务端从当前用户派生，客户端不得提交 `userId`。

## 接口分层

- 普通 JSON 接口统一使用 `/api/v1` 和 envelope。
- `/api/v1/conversations/{conversationId}/messages` 立即持久化用户消息、助手占位消息和 queued
  run，不等待 Context7 网络请求。
- `/api/v1/runs/{runId}` 提供权威 run 状态；`/events` 使用 SSE 回放 `meta/delta/done/error`；
  `/cancel` 和 `/retry` 分别处理用户停止与失败重试。
- `/api/v1/messages` 作为兼容入口保留，新的小程序聊天链路使用 run 语义。
- `/api/v1/health/context7` 执行绕过缓存的上游探针，供发布前置检查使用。

## 前端编排

- 页面只组合 feature public API 和 shared UI。
- `View + use同名Hook + Model` 保持三层结构。
- 网络调用进入 auth/chat application 层，Store 不执行网络副作用。
- 默认会话发送后立即进入 `queued`，通过 SSE 更新助手占位消息，并以 run 快照或消息回读兜底。
- `build:weapp` 产出 DevTools 可运行包；正式发布必须使用 `build:weapp:release`，并配置 HTTPS
  API 域名。
- `scripts/release/`
  负责发布环境校验、正式构建、制品清单、预览和开发版上传；体验版、提审和发布继续在公众平台人工执行，详见
  `docs/release/wechat-release.md`。

## 运维与安全

- 微信 AppSecret、JWT 密钥和数据库密码只进入后端环境变量。
- 日志不得输出 Authorization、code、refresh token、openid 或消息正文。
- Context7 使用进程级共享 `httpx.AsyncClient`、连接池、并发信号量、有限重试、`Retry-After`
  和短 TTL 缓存；请求走稳定可用的官方 MCP 主机，并通过 `resolve-library-id → query-docs`
  两步检索；健康探针绕过缓存。
- Alembic 是表结构唯一迁移入口，禁止通过数据库管理 UI 手工维护表结构。
