# Proposal

## Why

渲染契约仍携带历史遗留的消息类型 `doc` 与 `translation_jobs`（翻译域已迁出、`doc`
为历史多块兼容），前端仍为其维护映射与渲染注册表分支；同时多份文档残留已不存在的 `src/features/*`
旧分层引用。这使前后端契约多出死分支，文档与代码现状不一致。

## What Changes

- 后端 `MessageContent` union 移除
  `DocContent`、`TranslationJobRef`、`TranslationJobsResult`、`TranslationJobsMessageContent`
  及对应文本投影，仅保留 `text`/`markdown`/`table`/`form`/`blocks`。
- 新增 Alembic 数据迁移：历史 `doc` 行转为 `blocks`，历史 `translation_jobs` 行投影为 `markdown`
  可读占位，保证旧行仍可回读。
- `docs/api/openapi.yaml` 移除
  `DocMessageContent`、`TranslationJobsMessageContent`、`TranslationJobsResult`、`TranslationJobRef`
  组件与 `MessageContent` 分支，并重新生成客户端。
- 前端移除 `doc`/`translation_jobs` 领域类型、DTO 映射分支、`ChatRender` 的 `doc` kind、渲染注册表
  `doc` 分支与相关纯函数。
- 重新生成
  `docs/api/render-envelope.schema.json`（自动去除 legacy 定义），并同步前端镜像与契约测试。
- 修正 `docs/api/README.md`、`docs/architecture/technical-architecture.md`、`docs/product/prd.md` 中
  `src/features/*` 旧路径为现行分层路径。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `chat/render-contract`: 渲染信封类型集收缩为
  `text`/`markdown`/`table`/`form`/`blocks`，并新增历史遗留内容迁移后可读的要求。

## Impact

- 后端：`message.py` 模型与文本投影、Alembic 数据迁移、契约测试期望。
- 契约：`docs/api/openapi.yaml` 组件、生成客户端、`render-envelope.schema.json` 再生成。
- 前端：`chat-types.ts`、`chat-mapper.ts`、`chat-content.model.ts`、`registry.ts`、`blocks-render.model.ts`
  及相关单测。
- 文档：API README、技术架构、PRD 的路径与渲染契约描述。
- 平台：微信小程序优先；无样式变更；H5 仅保证可编译。
