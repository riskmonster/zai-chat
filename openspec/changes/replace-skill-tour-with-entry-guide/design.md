# Design

## Context

现有实现由 `backend/app/capabilities/prompts/manifest.py` 解析 `ui.tour_steps`，经 `/api/v1/skills`
下发后，前端将 `target/content/placement` 转换为 Taroify
Tour，并把已读状态写入本地 storage。该方案依赖元素定位和遮罩层，与入口表单、Composer 聚焦互不衔接。当前工作区已完成大部分
`ui.guide` 替换，本次收口类型、契约、依赖与门禁。

## Goals / Non-Goals

**Goals:**

- 用后端声明的 `guide` 驱动页内引导与 CTA。
- 入口引导与入口表单共用可滚动面板，不遮挡 Composer。
- 删除 Tour 遗留导出与直接依赖，保持分包与组件分层约束。
- 保持普通聊天、历史会话、表单参数收敛和 SSE 链路不变。

**Non-Goals:**

- 不改变聊天运行状态机、消息持久化或 SSE 契约。
- 不新增数据库字段或历史数据迁移。
- 不做独立引导编辑后台，也不支持富文本/Markdown 引导步骤。

## Decisions

### 1. 后端契约从定位步骤改为内容型 Guide

- `GuideStepSpec` 仅保存 `title/description`，`GuideSpec` 保存可选的 `title/description/cta_label`
  和最多 6 步。
- `/skills` 只输出 `guide`，不再输出依赖页面结构的 `tour_steps/target/placement`。
- 采用 OpenAPI 事实源更新后执行 `pnpm openapi` 生成客户端，不手改 `src/generated/openapi/**`。

### 2. 前端以入口面板替代遮罩 Tour

- `useChatDetailPage` 从预设技能读取 `guide`，维护 `entryScrollSeq` 与 `composerFocusSeq`
  两个显式序号。
- `ChatDetailView` 在消息为空且存在 guide、入口表单或加载态时，将引导和入口表单注入 Chat 的
  `entryContent`。
- `Chat` 仅在消息为空时渲染 `entryContent`，有消息后恢复 `ChatMessageList`。
- CTA 有表单时递增滚动序号定位 `chat-entry-form-*`；无表单时递增 Composer 聚焦序号。

### 3. Composer 聚焦使用显式 focusSeed

- `focusSeed` 通过序号变化触发聚焦，输入框 `onBlur`
  清除聚焦态，避免将普通文本输入状态混入聊天运行状态机。
- 采用组件实例级 hook 状态，不新增全局 store 字段。

### 4. 删除无用 Tour 依赖

- 删除 `src/shared/ui/shell.ts` 的 Tour/TourPlacement/TourStep 导出与 `app.ts` 的 Tour 样式导入。
- 移除直接依赖 `@taroify/hooks`；保留与本次迁移无关的现有依赖。

## Risks / Trade-offs

- [微信小程序滚动锚点生效时机] → `entryScrollSeq` 每次 CTA 都生成新 id 并由 ScrollView
  `scrollIntoView` 消费；需以微信模拟器/真机复核。
- [输入框聚焦在部分真机不自动弹起键盘] → Taro `focus`
  仅表达聚焦意图；验收入口需在微信开发者工具和真机确认。
- [`/skills` 字段替换对旧客户端不兼容]
  → 后端与小程序需同批发布；回滚时前后端一起回滚，OpenAPI 及生成客户端同步恢复。
- [新增 guide 样式处于样式冻结期]
  → 本设计不扩展视觉体系；沿用当前工作区已有 guide/entry 样式并只做间距去重。

## Migration Plan

1. 更新 `skill.yaml`、Pydantic manifest/schema、`/skills` 映射与 OpenAPI。
2. 重新生成 TypeScript OpenAPI 类型，更新前端目录映射与聊天入口组件。
3. 通过格式、契约、类型、Lint、前后端测试、weapp/H5 构建及微信开发者工具 Console 检查后发布小程序。
4. 回滚时回退本次提交并同时重建后端与小程序，无需数据库回滚。
