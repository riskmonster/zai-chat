# Proposal

## Why

聊天智能体的渲染信封（`markdown`/`table`/`form`/`blocks`）目前分散在 Pydantic 模型、`docs/api/openapi.yaml`
组件、前端 TypeScript 类型和 valibot SSE schema 四处手维护，缺少单一事实源与前端运行时校验；技能
`params_schema` 由手写 JSON Schema 子集校验器覆盖不完整。需要把「JSON
Schema 契约渲染」从编译期与测试期约束，升级为提交产物 + 前后端运行时强约束。

## What Changes

- 后端新增 `docs/api/render-envelope.schema.json`，作为结构化消息信封的唯一 JSON
  Schema 事实源，由 Pydantic `EnvelopeContent`/`MessageContent` 模型导出并提交冻结。
- 后端契约测试 SHALL 断言「Pydantic 模型 schema == 提交文件 == `openapi.yaml`
  组件」三者一致，防 component schema 漂移。
- 后端 `params_schema` 校验改用 `jsonschema` 库（新增运行时依赖），替换 `params.py` 的手写校验器。
- 前端新增 `@cfworker/json-schema`（无 `eval`/`new Function`，微信小程序安全），对回读的 assistant
  `content` 在进入渲染映射前做运行时校验，非法结构安全降级。
- 前端 valibot SSE schema 收紧为 strict object，对齐 `docs/api/sse-event.schema.json` 的
  `additionalProperties: false`，并补 parity 测试。

## Capabilities

### New Capabilities

- `chat/render-contract`: 结构化消息信封（`markdown`/`table`/`form`/`blocks`）的 JSON
  Schema 事实源、后端导出与前端运行时校验边界。

### Modified Capabilities

无。

## Impact

- 后端：`pyproject.toml` 新增 `jsonschema`；`params.py` 校验实现替换；`structured.py`
  导出 schema；新增/调整契约测试。
- 契约：新增 `docs/api/render-envelope.schema.json`；`openapi.yaml`
  组件保持为传输契约并与该文件一致；SSE 契约不改变线上格式。
- 前端：`package.json` 新增 `@cfworker/json-schema`；消息回读与渲染映射之间插入运行时校验；valibot
  SSE schema 收紧；新增前端契约测试。
- 平台：微信小程序优先；新增前端校验器必须无 `eval`/`new Function`；H5 仅保证可编译。

## Out of Scope

- 模型侧结构化输出升级（LiteLLM `json_schema` response_format、`instructor` 重试）本期不做，保留现有
  `json_object` + 流后校验 + markdown 兜底。
- 不引入 `formily`/`react-jsonschema-form` 等第二套表单框架，保持现有 Taroify 表单渲染器。
