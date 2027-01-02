# Proposal

## Why

技能入口当前使用遮罩式 Tour，引导依赖页面元素 id、定位参数与本地“已看过”状态，既会打断首次进入，也无法直接衔接入口表单和输入框。需要把引导改为技能入口内的固定说明面板，使“了解怎么用 → 选择范围 → 开始问答”成为连续流程。

## What Changes

- 后端技能 UI 元数据以结构化 `ui.guide` 替代
  `ui.tour_steps`，支持标题、说明、有序步骤和可选 CTA 文案。
- `/api/v1/skills` 返回 `guide`，二级技能可覆盖一级技能引导。
- OpenAPI 契约同步更新并重新生成前端客户端类型。
- 技能空态由独立滚动入口面板承载引导与入口表单；CTA 在有表单时滚动到表单，无表单时聚焦 Composer。
- 移除 Taroify Tour 的页面遮罩、定位转换、本地已读标记及无用依赖。
- 保持历史会话、普通聊天、入口表单提交和 SSE 消息链路不变。

## Capabilities

### New Capabilities

- `chat/skill-entry-guide`: 技能入口展示后端下发的引导步骤，并与入口表单、Composer 聚焦形成连续开始流程。

### Modified Capabilities

无。

## Impact

- 后端：prompt manifest、Skill API schema、`/skills` 映射、literature `skill.yaml` 与契约/集成测试。
- 契约：`docs/api/openapi.yaml` 与生成客户端；无数据库迁移、无 SSE 契约变化。
- 前端：聊天详情入口编排、Chat 空态面板、Composer 聚焦种子、技能目录映射与引导组件。
- 平台：微信小程序优先；H5 仅验证可编译，不替代微信开发者工具验收。
