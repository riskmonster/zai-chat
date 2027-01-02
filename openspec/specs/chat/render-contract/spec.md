# chat/render-contract Specification

## Purpose

定义结构化消息信封（`markdown`/`table`/`form`/`blocks`）的唯一 JSON
Schema 事实源，以及前后端对该契约的运行时校验边界，保证智能体输出到客户端渲染之间没有契约漂移。

## Requirements

### Requirement: 渲染信封存在唯一提交的 JSON Schema 事实源

仓库 SHALL 提交一份 `docs/api/render-envelope.schema.json`，作为消息内容信封的 JSON
Schema 事实源；信封类型 MUST 仅包含
`text`/`markdown`/`table`/`form`/`blocks`，后端 Pydantic 模型导出的 schema 与
`docs/api/openapi.yaml` 中的消息内容组件 MUST 与该文件保持一致。

#### Scenario: 后端模型 schema 与提交文件一致

- **WHEN** 后端从 `MessageContent`/`EnvelopeContent` 模型导出 JSON Schema
- **THEN** 契约测试断言其与提交的 `render-envelope.schema.json` 一致，任一漂移使测试失败

#### Scenario: 传输契约组件与事实源一致

- **WHEN** `docs/api/openapi.yaml` 中消息内容组件发生变化
- **THEN** 契约测试断言其定义的信封结构与 `render-envelope.schema.json` 一致，且不包含历史
  `doc`/`translation_jobs` 类型

### Requirement: 前端在渲染前校验回读消息内容

微信小程序前端 SHALL 在把回读的 assistant `content` 交给渲染分发器之前，用无 `eval`/`new Function`
的 JSON Schema 校验器校验其结构；未知类型或结构非法的内容 MUST
NOT 进入对应渲染器，而是安全降级为可读占位或纯文本，且不得向用户展示原始 JSON。

#### Scenario: 合法信封正常渲染

- **WHEN** 回读消息内容为合法的 `markdown`/`table`/`form`/`blocks` 信封
- **THEN** 前端按既有 `ChatRender` 映射渲染，行为与改造前一致

#### Scenario: 非法信封安全降级

- **WHEN** 回读消息内容缺少必要字段或包含未知 `type`
- **THEN** 前端不崩溃、不渲染原始 JSON，而是渲染安全占位或降级为纯文本

### Requirement: 技能参数按完整 JSON Schema 校验

后端 SHALL 依据技能声明的 `params_schema` 完整校验请求参数，覆盖
`pattern`、`format`、`required`、嵌套对象、数组与组合关键字；校验失败 MUST 返回稳定错误码，不进入模型调用。

#### Scenario: 非法参数被拒绝

- **WHEN** 请求携带违反 `params_schema`（例如不满足 `pattern` 或缺 `required`）的技能参数
- **THEN** 后端返回稳定错误码并拒绝该 run，不产生模型调用

#### Scenario: 合法参数继续执行

- **WHEN** 请求携带满足 `params_schema` 全部约束的技能参数
- **THEN** 后端按既有流程准备 run 并进入模型调用

### Requirement: SSE 事件校验与 JSON Schema 契约一致

前端 SHALL 按 `docs/api/sse-event.schema.json` 声明的 `additionalProperties: false`
约束校验 SSE 事件，拒绝未知字段与未知事件类型，并把校验失败视为可重连的流错误。

#### Scenario: 契约内事件被接受

- **WHEN** 服务端下发契约声明的 `meta`/`delta`/`usage`/`tool`/`done`/`error`/`heartbeat` 事件
- **THEN** 前端按既有去重与终止语义处理

#### Scenario: 越界事件被拒绝

- **WHEN** 服务端下发包含未知顶层字段或未知 `type` 的事件
- **THEN** 前端按流错误处理，不把该事件注入消息状态

### Requirement: 历史遗留消息内容迁移后可读

后端 SHALL 提供数据迁移，把历史 `doc` 消息内容转为 `blocks`、历史 `translation_jobs` 消息内容投影为
`markdown` 可读占位；迁移完成后，旧消息 MUST 仍可正常回读，且 `doc` 的块内容 MUST NOT 丢失。

#### Scenario: 历史 doc 消息迁移为 blocks

- **WHEN** 数据库中存在 `type: doc` 的历史消息
- **THEN** 迁移将其改写为 `type: blocks` 且保留原 blocks 序列，回读不报错

#### Scenario: 历史 translation_jobs 消息投影为可读占位

- **WHEN** 数据库中存在 `type: translation_jobs` 的历史消息
- **THEN** 迁移将其改写为 `markdown` 占位文本，回读不报错
