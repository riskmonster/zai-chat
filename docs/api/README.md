# API 约定

> Canonical schema：[openapi.yaml](./openapi.yaml) SSE 事件：[sse-events.md](./sse-events.md)

## 通用规则

- API 前缀：`/api/v1`
- 鉴权：`Authorization: Bearer <accessToken>`
- JSON 字段：camelCase
- 时间：ISO 8601 UTC
- 数据库字段：snake_case，仅后端内部使用
- 列表分页：游标分页，不使用页码偏移
- 写操作：支持客户端幂等键或 `clientMessageId`
- 错误：稳定业务码、HTTP 状态码和 `requestId`

## JSON 成功响应

普通 JSON 接口沿用当前前端请求适配器需要的 envelope：

```json
{
  "code": 0,
  "message": "ok",
  "requestId": "req_...",
  "data": {}
}
```

前端生成代码通过 `src/shared/api/openapi-request.ts` 解包 `data`。

## 错误响应

```json
{
  "code": "AUTH_EXPIRED",
  "message": "登录已过期",
  "requestId": "req_..."
}
```

HTTP 状态码与业务错误码同时存在。客户端不得依赖文本判断错误类型。

## 分页

请求：

- `cursor`：可选，不透明字符串；
- `limit`：默认 20，最大 50。

响应：

```json
{
  "items": [],
  "nextCursor": null
}
```

## 聊天写入

提交用户消息采用两阶段流程：

1. `POST /conversations/{id}/messages`：幂等创建用户消息和 run，返回 `201`；
2. `GET /runs/{runId}/events`：订阅 SSE；
3. `GET /runs/{runId}`：查询最终状态，用于断线恢复。

SSE 不是数据事实源，最终消息和状态必须落库。

## 登录与单条消息垂直切片

当前后端基线先实现以下最小闭环：

- `POST /auth/wx-login`：微信 code 登录并 upsert 用户；
- `POST /auth/refresh`：轮换 refresh token；
- `POST /auth/logout`：递增 token 版本并撤销旧 access token；
- `GET /users/me`：验证当前用户；
- `POST /messages`：写入当前用户默认会话的一条消息；
- `GET /messages`：回读当前用户默认会话消息。

`/messages` 是阶段一持久化接口，不创建 run、不返回
`assistantMessageId`，也不代表 AI 回复已经实现。默认会话 ID 由服务端直接使用当前用户 ID，不接受客户端提交
`userId`。相同 `clientMessageId` 和相同正文是幂等重试；相同 ID 对应不同正文时返回 `409`。

## 代码生成

```bash
pnpm.cmd openapi
```

完整校验并重新生成：

```bash
pnpm.cmd contract:check
```

- 输入：`docs/api/openapi.yaml`
- 输出：`src/generated/openapi/**`
- 请求适配：`src/shared/api/openapi-request.ts`
- 生成目录禁止手改
- SSE 路径从普通生成代码中排除，由 `src/shared/api/sse/` 和
  `src/pages/chat/services/chat-stream.service.ts` 分层适配

## 渲染信封 schema

消息内容信封（`text`/`markdown`/`table`/`form`/`blocks`）另有一份独立 JSON Schema 事实源：
`docs/api/render-envelope.schema.json`。它由后端 Pydantic `MessageContent`
判别联合导出，前端在渲染前用无 `eval` 的校验器按此 schema 校验回读内容。

再生成（在后端目录执行）：

```bash
cd backend
.venv/Scripts/python.exe scripts/export_render_schema.py
```

该文件与 `openapi.yaml` 的 `MessageContent` 组件由
`backend/tests/contract/test_render_envelope_schema.py` 锁定一致；修改消息内容模型时必须同步再生成。

## 兼容性

- 新增字段保持向后兼容；
- 删除或重命名字段必须提升 API 路径版本；
- 枚举新增值需要确认旧客户端降级行为；
- OpenAPI 变更和前端生成代码应在同一个 PR 中提交。

## 维护 SOP（后端改动时）

API 变更必须三处同步，否则 CI 契约测试失败：

1. `docs/api/openapi.yaml`：契约事实源，新增/变更 path+method+`operationId`+schema； `operationId`
   是前端 codegen 的函数名，**改名 = breaking change**。
2. `backend/config/api/routes.yaml`：路由编排清单，登记 method/path/`operation_id`/
   `auth`/`response` 形态（`envelope`/`sse`/`raw`/`empty`）；后端启动时 `app/api/manifest.py`
   会把清单与实际路由双向校验，不一致直接启动失败。
3. 路由 handler 的 `operation_id=` decorator 参数必须与 yaml 一致（位于
   `backend/app/api/v1/<domain>/`）。

漂移防线：`backend/tests/contract/test_openapi_drift.py` 断言 FastAPI 实际路由 ↔ `openapi.yaml` ↔
`routes.yaml` 三者双向一致（path 参数名归一化，operationId 精确比对）。
