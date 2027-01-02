# Tasks

## 1. 后端：移除 legacy 类型并加数据迁移

- [x] 1.1 新增
      `backend/alembic/versions/20270102_0022_render_contract_cleanup.py`：`doc`→`blocks`、`translation_jobs`→`markdown`
      占位，`down_revision` 为 `20261228_0021`；验证
      `cd backend; .venv\Scripts\alembic.exe upgrade head` 成功且 dev 库 1 条 doc 行改写为 blocks
- [x] 1.2 `backend/app/domains/chat/schemas/message.py` 删除
      `DocContent`、`TranslationJobRef`、`TranslationJobsResult`、`TranslationJobsMessageContent` 及
      `MessageContent`/`message_content_to_text` 对应分支；验证
      `cd backend; .venv\Scripts\python.exe -m pytest tests/unit/domains/chat tests/contract -q`
      通过
- [x] 1.3 更新 `backend/tests/contract/test_render_envelope_schema.py` 期望类型集仅含
      `text/markdown/table/form/blocks`；验证该测试通过
- [x] 1.4 重新生成 `docs/api/render-envelope.schema.json` 与前端镜像；验证不含
      `DocContent`/`TranslationJob` 定义

## 2. 契约：OpenAPI 与客户端

- [x] 2.1 `docs/api/openapi.yaml` 移除
      `DocMessageContent`、`TranslationJobsMessageContent`、`TranslationJobsResult`、`TranslationJobRef`
      组件与 `MessageContent` 两个分支；验证 `pnpm contract:check` 通过
- [x] 2.2 `pnpm openapi` 重生成客户端，确认 `src/generated/openapi/types.ts` 不再含
      `TranslationJobRef`/`DocMessageContent`；验证 `git diff --name-only` 仅包含生成目录预期文件

## 3. 前端：清理 legacy 映射与注册表

- [x] 3.1 `src/pages/chat/models/chat-types.ts` 删除
      `ChatTranslationJobRef`、`doc`/`translation_jobs` 分支与 `translationJobsToText`；验证
      `pnpm typecheck` 通过
- [x] 3.2 `src/pages/chat/services/chat-mapper.ts` 删除 `toTranslationJobRefs` 与
      `doc`/`translation_jobs` 分支；验证 `pnpm test:run` mapper 用例通过
- [x] 3.3
      `src/shared/ui/chat/models/chat-content.model.ts`、`blocks/registry.ts`、`blocks/renderers/blocks-render.model.ts`
      移除 `doc` kind 与注册表分支；验证 `pnpm typecheck` 通过
- [x] 3.4 更新 `tests/unit/pages/chat/chat-types.test.ts` 的 doc 投影用例为 blocks；验证
      `pnpm test:run` 通过

## 4. 文档：修正旧分层路径与契约描述

- [x] 4.1 `docs/api/README.md` 修正 `src/features/chat/api/chat-stream.ts` →
      `src/pages/chat/services/chat-stream.service.ts`，并去掉渲染信封描述中的
      `translation_jobs`/`doc` 遗留字样；验证 prettier 通过
- [x] 4.2 `docs/architecture/technical-architecture.md` 修正 `src/features/chat/*` 为现行
      `src/pages/chat/*`/`src/shared/config/chat-skills.ts`；验证 prettier 通过
- [x] 4.3 `docs/product/prd.md` 7.2 节路径修正为 `src/pages/**`/`src/shared/**`
      现行分层；验证 prettier 通过

## 5. 集成门禁

- [x] 5.1 后端：`cd backend; .venv\Scripts\python.exe -m pytest tests/unit tests/contract -q`、`ruff check app tests alembic`、`pyright --pythonpath .venv\Scripts\python.exe`
      通过
- [x] 5.2 前端：`pnpm contract:check`、`pnpm typecheck`、`pnpm lint`、`pnpm test:run` 通过
- [x] 5.3 构建与格式：`pnpm build:weapp`、`pnpm build:h5`、`pnpm format:check` 通过

## Workflow follow-up

- 交付门禁通过后归档本 change 并合并 `chat/render-contract` 增量规格。
