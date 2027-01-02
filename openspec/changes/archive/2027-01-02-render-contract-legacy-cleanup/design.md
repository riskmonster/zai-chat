# Design

## Context

`MessageContent` union（`backend/app/domains/chat/schemas/message.py`）仍含 `DocContent` 与
`TranslationJob*` 两个 legacy 读模型；`docs/api/openapi.yaml` 中对应组件标记 `deprecated`；前端仍在
`chat-types.ts`/`chat-mapper.ts`/`registry.ts` 维护其映射。详见 proposal.md - Why。

## Goals / Non-Goals

**Goals:**

- 让消息内容信封收敛为 `text`/`markdown`/`table`/`form`/`blocks` 五类。
- 用 Alembic 迁移保证历史 `doc`/`translation_jobs` 行仍可回读且不丢 `doc` 块内容。
- 统一文档中的前端分层路径为现行 `src/pages/chat/**`/`src/shared/**`。

**Non-Goals:**

- 不改线上 SSE wire format，不动 `sse-event.schema.json`。
- 不迁移生产数据库之外的任何存储，不改样式，不引入新依赖。

## Decisions

### 1. 用 Alembic 数据迁移承载历史行改写

新增 `20270102_0022_render_contract_cleanup`，在单事务内：

- `doc` → `{"type":"blocks","result":{"blocks":<原 blocks>}}`；
- `translation_jobs` → `{"type":"markdown","result":{"text":"[文档翻译任务] <文件名>"}}`。

SQL 用 `jsonb_build_object` 就地改写 `messages.content`；只处理
`content->>'type' IN ('doc','translation_jobs')` 的行。`doc.blocks` 为 JSON 数组时直接并入
`blocks.result.blocks`；异常行（blocks 非数组）回退为 `markdown` 占位。

- 备选：保留 legacy 类型只做前端忽略。否决——契约仍留死分支，未达成清理目标。
- 备选：删除旧行。否决——丢历史数据，违背“旧消息可回读”。

### 2. 契约事实源同步由生成脚本驱动

`docs/api/openapi.yaml` 手工移除 legacy 组件后运行 `pnpm openapi`
重生成客户端；`render-envelope.schema.json` 由 `export_render_schema.py`
重生成（Pydantic 模型已删 legacy 类，自动去 `$defs`），前端镜像同步。

### 3. 前端清理映射与注册表

删除 `ChatTranslationJobRef`、`MessageContent` 的 `doc`/`translation_jobs`
分支、`toMessageRender`/`messageContentToText` 对应分支、`chat-mapper.ts` 的 `toTranslationJobRefs`
与 `doc`/`translation_jobs` 分支、`registry.ts` 的 `doc` 入口、`chat-content.model.ts` 的 `doc`
kind、`blocks-render.model.ts` 的 `'doc'` 提取。`chat-types.test.ts` 中 `doc` 投影用例改为
`blocks`。

## Risks / Trade-offs

- [生产库存在未知数量的历史 doc/translation_jobs 行] → 迁移在 deploy 时随 `alembic upgrade heads`
  幂等执行；dev 库已核实仅 1 条 `doc`、0 条 `translation_jobs`。
- [openapi 组件与 Pydantic 模型再次漂移] → `test_render_envelope_schema.py`
  三方一致性断言继续锁死，并更新期望类型集。
- [历史行结构异常] → 迁移对 `blocks` 非数组回退 markdown 占位，不中断升级。

## Migration Plan

- 迁移与代码同 PR 合入；部署顺序：先合入后端（迁移+模型+契约），再合入前端（清理映射+契约）。
- 回滚：迁移不可逆（jsonb 原地改写），但信息未丢；如确需回退，保留旧 `doc`/`translation_jobs`
  分支的上一版本可读，数据不受损。

## Open Questions

无。
