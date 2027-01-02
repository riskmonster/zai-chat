# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: 历史遗留消息内容迁移后可读

后端 SHALL 提供数据迁移，把历史 `doc` 消息内容转为 `blocks`、历史 `translation_jobs` 消息内容投影为
`markdown` 可读占位；迁移完成后，旧消息 MUST 仍可正常回读，且 `doc` 的块内容 MUST NOT 丢失。

#### Scenario: 历史 doc 消息迁移为 blocks

- **WHEN** 数据库中存在 `type: doc` 的历史消息
- **THEN** 迁移将其改写为 `type: blocks` 且保留原 blocks 序列，回读不报错

#### Scenario: 历史 translation_jobs 消息投影为可读占位

- **WHEN** 数据库中存在 `type: translation_jobs` 的历史消息
- **THEN** 迁移将其改写为 `markdown` 占位文本，回读不报错
