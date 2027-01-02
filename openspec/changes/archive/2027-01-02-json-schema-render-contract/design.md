# Design

## Context

渲染信封结构已在
`backend/app/domains/chat/schemas/message.py`（Pydantic 判别联合）、`docs/api/openapi.yaml`（components）、`src/pages/chat/models/chat-types.ts`（TS 类型）与
`src/pages/chat/services/chat-stream.service.ts`（valibot SSE）四处手维护。普通 JSON 走
`openapi-ts-request` 生成客户端；SSE 走 `@/shared/api/sse`。详见 proposal.md - Why。

## Goals / Non-Goals

**Goals:**

- 让 `docs/api/render-envelope.schema.json`
  成为结构化消息信封的唯一事实源，并用契约测试锁死三处一致性。
- 让 `params_schema` 校验使用完整 JSON Schema 语义。
- 让前端运行时对回读内容与 SSE 事件做无 `eval` 的强校验。

**Non-Goals:**

- 不改线上 SSE/OpenAPI 的 wire format，不新增消息类型。
- 不升级模型侧 structured outputs（保持 `json_object` + 流后校验 + markdown 兜底）。
- 不引入第二套表单框架或改动样式。

## Decisions

### 1. 事实源从 Pydantic 导出并提交，而非手写

在 `backend/app/capabilities/llm/structured.py` 增加导出函数，把 `MessageContent`（或仅
`EnvelopeContent`）的 `TypeAdapter.json_schema()` 序列化为
`docs/api/render-envelope.schema.json`，由脚本 `backend/scripts/export_render_schema.py`（或复用
`python -m` 入口）生成并提交。

- 备选：手写 schema 文件。否决——手写会让事实源再次漂移，Pydantic 已是运行时校验器。
- 备选：以 `openapi.yaml`
  组件为唯一源。否决——openapi.yaml 是传输契约，组件缺少 Pydantic 的判别联合元数据，且不在运行时被后端直接消费。

### 2. 一致性用后端契约测试断言，而非依赖人工同步

新增 `backend/tests/contract/test_render_envelope_schema.py`：用 `openapi_spec.py` 提取
`openapi.yaml` 的 `MessageContent`/`EnvelopeContent`（如有）组件，与提交文件、Pydantic
`model_json_schema()` 做语义比对。比对采用规范化后的 `json.loads` 深比较；字段顺序差异忽略。

### 3. `params_schema` 用 `jsonschema` 库替换手写校验

`backend/app/capabilities/prompts/params.py` 的 `validate_skill_params` 改为用
`jsonschema.Draft202012Validator`（或与 skill
schema 声明版本一致）校验，`MAX_PARAM_STRING_LENGTH`/`MAX_PARAMS_COUNT` 保留为外层护栏。新增
`jsonschema` 运行时依赖。`_validate_value`/`_matches_json_type`
删除，`_render_body`/`render_skill_prompt` 不变。

- 备选：`fastjsonschema`。否决——其 draft 支持与错误信息不如
  `jsonschema`，且后者与 Pydantic 导出的 draft 2020-12 一致。
- 备选：用 Pydantic `TypeAdapter` 动态构造。否决——Pydantic 消费的是 Python 类型，不是任意 JSON
  Schema 文档。

### 4. 前端运行时校验选 `@cfworker/json-schema`

微信小程序禁用 `eval`/`new Function`，ajv 默认 codegen 不可用，因此运行时校验选
`@cfworker/json-schema`（纯求值、支持 draft
2019-09/2020-12、体积小）。在消息回读映射链（`chat-mapper.ts` →
`toMessagePage`）之后、`toMessageRender` 之前插入
`validateMessageContent`；非法时返回安全降级 content（`type: 'text'` + 占位文案）。

- 备选：ajv 运行时。否决——小程序环境 `new Function` 被禁。
- 备选：typebox `Value`。可接受但需同时改类型源，本次仅做校验、保留现有 TS 类型，故不引入。
- 备选：继续仅靠编译期类型。否决——正是本次要补的运行时缺口。

### 5. valibot SSE schema 收紧并加 parity 测试

`chatRunEventSchema` 的每个 `v.object` 改为 `v.strictObject`（v1 语义为 `rest: v.never()`），对齐
`sse-event.schema.json` 的 `additionalProperties: false`。新增前端契约测试断言 valibot
schema 的关键约束与 `sse-event.schema.json`
对齐（事件类型枚举、必填字段、`additionalProperties:false`）。

## Risks / Trade-offs

- [前端运行时校验引入小程序包体增量] → 仅在消息映射入口校验，且 `@cfworker/json-schema`
  无重型依赖；用 `build:weapp` 的体积报告复核。
- [`params_schema` 收紧后，历史上能通过的参数可能被拒]
  → 属预期行为；受影响面仅 literature 参数（`discipline`
  枚举等已满足现有声明），契约测试覆盖合法/非法两类。
- [后端若未来新增消息类型，提交 schema 与前端校验器需同步]
  → 契约测试强制后端先改事实源再改代码；前端未注册的 `type` 降级为占位而非崩溃。
- [SSE strict 校验对后端未来新增字段敏感] → 与既有 `additionalProperties:false`
  契约一致，新增字段本应视为契约变更并走 contract 测试。

## Migration Plan

- 后端无数据库迁移；前端无样式变更。
- 部署顺序：先合入后端（新增依赖 +
  schema 文件 + 契约测试），再合入前端（新增依赖 + 运行时校验）；两侧契约测试在 CI 门禁内即验证。
- 回滚：移除运行时校验调用即回到旧行为；schema 文件与依赖可独立回退，无数据迁移风险。

## Open Questions

无。
