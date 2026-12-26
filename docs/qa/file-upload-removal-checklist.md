# 上传文件链路完整删除——闭环清单

状态：已实施完成（2026-12-27），全量验证通过日期：2026-12-26（调研）/ 2026-12-27（实施）

## 最终口径（与调研期不同，已确认）

- **文档翻译保留**：新增 `POST /api/v1/translations/upload` 直传端点（multipart → translation
  storage），不再依赖 `files` 行；翻译产物 docx 仅落 `translation_storage_dir`，不再回写 files
  artifact。
- **`/files/exports` 导出端点删除**：聊天回答导出 md/docx 随链路一并移除。
- **`files` 表与 `translation_jobs.file_id` 删除**：alembic `20261227_0020_drop_files`。
- **`data/files` 磁盘删除**；`data/translations` 保留（翻译任务仍在用）。
- **聊天附件链路全删**：`attachment_ids`、附件上下文注入、composer 附件 UI、历史消息附件标签均移除；composer「+」按钮改作翻译文档直传入口（`onPickDocument`
  → `handleTranslateDocument` → 独立任务卡片，渲染于消息区底部 `translationJobPanels`）。

## 实施清单

### 后端

- [x] `app/api/v1/files/` 整删；`app/api/v1/router.py` 摘除挂载
- [x] `app/api/v1/translation/router.py` 新增 `/translations/upload`（filename/docType 表单字段）
- [x] `app/domains/files/` 整删（extract/parsing/rendering/schemas/storage/store）
- [x] `app/domains/chat/document_translation.py` 删除；翻译编排并入 translation 域
- [x] `app/repositories/files.py`、`app/db/models/file.py` 删除；`translation.py` 去 `file_id`
- [x] `app/api/v1/chat/conversations.py` 附件链路摘除（~130 行）
- [x] chat schemas/generation：`attachment_ids`、`attachments`、attachment_context 全删
- [x] `translation/jobs.py` 去 files artifact 回写；`render_markdown_docx`
      迁至 capabilities/document
- [x] `config.py` file_*/attachment 相关配置清理；`config/api/routes.yaml` 同步
- [x] alembic `20261227_0020_drop_files.py`：drop files 表 + translation_jobs.file_id
- [x] `docs/api/openapi.yaml`、`docs/api/sse-events.md` 同步

### 前端

- [x] `src/shared/api/files/`、`file.service.ts` 删除（此前已删）
- [x] `translations-api.ts` `uploadDocument` 直传封装（multipart + filename）
- [x] chat-api/chat.service/chat-types/chat-mapper 附件字段清理
- [x] `useChatDetailPage`：附件状态机删除；新增 standaloneJobIds +
      `handleTranslateDocument`/`dismissTranslationJob`；面板构建抽为 `buildJobPanel`
- [x] composer 语义重命名：`onAttachFile`→`onPickDocument`、
      `handleAttachFile`→`handlePickDocument`、`hasAttach`→`hasDocumentPicker`、
      `attachAria`→`pickDocumentAria`（shared/ui/chat 全链路）
- [x] `ChatMessageExtra` 收敛为 translationJobs 单形态；EXPORT 消息动作删除
- [x] 死样式清理：`.chat-composer__attachments`、`.chat-message__attachments`
- [x] `src/generated/openapi/` 重新生成（files.ts/medRag.ts 删除）

### 测试

- [x] 后端 `tests/unit|contract|integration`：419
      passed；files/translation 旧用例改写（直传建任务、移除端点 404 断言）
- [x] 前端 vitest：249
      passed（chat-document.model.test.ts 重写为直传口径，chat-detail-page.model.test.ts 去 EXPORT）

## 验证结果

- 后端：`pytest tests -q` 419 passed / ruff 0 errors / pyright strict 0 errors
- 前端：vitest 249 passed / `tsc --noEmit` 0 errors / eslint strict-type-checked 0 errors / prettier
  check 通过 / `pnpm contract:check` 通过

## 部署注意（遗留人工项）

- 生产库执行 `alembic upgrade head` 应用 `20261227_0020_drop_files`（drop
  files 表、translation_jobs.file_id 列）。历史 translation_jobs 行的 file_id 随列删除。
- 服务器 `data/files/` 磁盘残留需手动清理（compose 卷内）；`data/translations/` 保留。
- 旧版本小程序缓存的历史消息若含 attachments 字段，后端不再返回，前端 mapper 已兼容缺省。
