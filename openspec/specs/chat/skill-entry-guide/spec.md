# chat/skill-entry-guide Specification

## Purpose

让技能入口在页面内展示后端配置的使用说明，并把用户从“了解步骤”连续引导到范围选择或直接输入问题，避免遮罩式 Tour 打断流程。

## Requirements

### Requirement: 技能目录可下发结构化入口引导

技能目录接口 SHALL 为声明了引导配置的技能返回可选
`guide`，其中包含标题、说明、有序步骤与可选 CTA 文案；旧 `tourSteps` 字段 MUST
NOT 再出现在响应中。二级技能声明的引导 SHALL 覆盖一级技能引导，未声明时 MUST 回退到一级技能。

#### Scenario: 展示文献技能引导

- **WHEN** 客户端请求可见技能目录
- **THEN** `literature` 返回包含 3 个有序步骤与 CTA 文案的 `guide`，响应中不包含 `tourSteps`

#### Scenario: 二级技能回退一级引导

- **WHEN** 子技能未配置自己的 `guide`
- **THEN** 前端解析入口预设时使用所属一级技能的 `guide`

### Requirement: 技能空态以页内面板展示引导与入口表单

新建技能会话且尚无消息时，页面 SHALL 在消息区与 Composer 之间渲染可滚动入口面板，按顺序展示引导标题、说明、步骤、CTA及可用入口表单。存在入口表单加载中或已加载时，引导与表单 SHALL 位于同一滚动容器内且不遮挡 Composer。

#### Scenario: 首次进入文献技能

- **WHEN** 用户首次进入 `literature` 新会话且消息为空
- **THEN** 页面展示文献问答引导和入口表单，不出现遮罩 Tour，也不依赖本地“已看过”标记

### Requirement: 引导 CTA 衔接到下一步操作

用户点击引导 CTA 时，如果入口表单存在，页面 SHALL 滚动到表单锚点；如果入口表单不存在，页面 SHALL 聚焦 Composer 输入框。CTA
MUST NOT 发送消息或改写会话参数。

#### Scenario: 有入口表单时点击 CTA

- **WHEN** 文献技能入口已加载表单且用户点击“开始问答”
- **THEN** 入口面板滚动到表单区域，Composer 不因该操作被强制聚焦

#### Scenario: 无入口表单时点击 CTA

- **WHEN** 技能入口只有引导而没有表单且用户点击 CTA
- **THEN** Composer 输入框获得焦点，不产生新消息

### Requirement: 非入口与已有消息场景保持原聊天行为

有消息的历史或新会话 MUST
NOT 被入口引导面板替换；没有引导或入口表单的技能空态 SHALL 保持现有欢迎与 Composer 行为。入口表单提交仍只收敛技能参数，首条真实用户消息提交后才进入消息列表。微信小程序为主要验收平台，H5 仅要求同逻辑可编译运行。

#### Scenario: 发送首条消息后切换到消息列表

- **WHEN** 用户在技能入口面板完成必要选择并发送首条消息
- **THEN** 页面退出入口面板并展示既有消息列表与流式回答
