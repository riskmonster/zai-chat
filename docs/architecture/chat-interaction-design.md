# 聊天交互设计（Figma / 21st）

> 设计产物：
>
> - Figma：[AI 聊天智能体 · 聊天交互设计](https://www.figma.com/design/pZHkisvKBpGnudiWpzTmzA)
> - 21st 可点击原型：[https://21st.dev/a/a5f75b83-f060-44b5-9e01-5908b3ead978](https://21st.dev/a/a5f75b83-f060-44b5-9e01-5908b3ead978)

本设计直接复用 `src/shared/ui/chat` 的组件交互，不引入新的视觉体系。视觉 token 对齐
`src/styles/app.scss`（主色 `--app-primary: #087f68`、背景 `--app-bg: #f6f8f7` 等）。

## 屏幕与 src 组件映射

| 设计屏               | 复用的组件 / 能力                                        | src 位置                                                                         |
| -------------------- | -------------------------------------------------------- | -------------------------------------------------------------------------------- |
| 01 会话列表          | 会话项、新对话、删除、空态                               | `src/pages/chat/index.tsx` + `src/pages/chat/views/chat-list-view.tsx`           |
| 02 聊天详情·空态引导 | 首进引导（问候 + 分步 + CTA）                            | `src/shared/ui/chat/guide/ChatGuide.tsx`                                         |
| 03 聊天详情·消息流   | 消息列表、bubble/document 布局、答后建议 chips、composer | `src/shared/ui/chat/Chat.tsx`、`message-list/`、`suggestion-chips/`、`composer/` |
| 04 生成中·停止       | 思考态 + 秒级计时、发送↔停止切换                         | `message-list/`（thinking）、`composer/`（`runState` 驱动）                      |
| 05 消息操作          | 长按 ActionSheet（复制/重新生成/删除）                   | `message-list/`（`resolveMessageActions`）                                       |
| 06 入口表单          | 结构化入口表单渲染                                       | `src/shared/ui/chat/blocks/ChatRender.tsx`（form renderer）                      |

## 交互要点

- `Chat` 是组合根，拆分为「消息列表区」与「输入栏区」两组 props，空态时可替换为入口面板。
- 消息分两种布局：用户 `bubble`（右对齐）、AI `document`（结构化渲染，左对齐）。
- 输入栏为文本/语音双态，生成中主按钮由「发送」切换为「停止」。
- 答后建议 chips 仅挂在最后一条 assistant 消息上，点击即作为用户消息发送。
- 长按消息触发 ActionSheet，破坏性操作（删除）需二次确认。

## 精修 token 规范（Tavily 调研后）

依据 ChatGPT / Claude / Perplexity 的界面拆解与 Apple HIG / Material /
WCAG 交叉验证，精修后的基线如下（390pt 画布）：

| 维度          | 规范                                                       |
| ------------- | ---------------------------------------------------------- |
| 正文字号/行高 | 15px / 1.6（聊天正文），16px / 1.4（AI 文档标题）          |
| 标题字号/行高 | 17px / 1.4（导航/卡片标题），20px / 1.3（引导标题）        |
| 元信息        | 11px / 1.4（时间/日期），13px / 1.5（摘要/步骤说明）       |
| 主按钮        | 实心主色，胶囊，高 48（CTA/提交），标签 15/600             |
| 图标按钮      | 44×44 圆形（发送/停止/语音），图标 20                      |
| 快捷 chips    | 描边胶囊，高 36，横向 padding 12，标签 13/500，间距 8      |
| 间距栅格      | 屏边距 16、卡片内边距 16、消息轮次间距 16，8pt 基础栅格    |
| 用户气泡      | 主色实心、白字、圆角 18 + 右下 4、最大宽 76%、内边距 12×14 |
| AI 文档卡     | 白面 + 1px 描边、圆角 18 + 左上 4、内边距 16、正文 15/1.6  |
| 输入区        | 输入字号 ≥16（防 iOS 聚焦缩放）、发送钮 44×44、底部安全区  |

## 思考与推理渲染规范（DeepSeek / WorkBuddy 调研后）

参考 DeepSeek「深度思考」与 WorkBuddy「步骤进度」的移动端反馈，思考回复采用「思考中 → 已思考」两态，推理链与最终答案分层呈现：

- 思考中：头像下显示「正在思考」+ 用时秒数（如 `12s`）+ 三点脉冲；进度用不确定扫光条（230×4 轨道 +
  80×4 高亮段，主色 70% 透明度），不使用假百分比——2–10s 短思考用时间与脉冲这类非精确反馈，避免 NN/g 显示惯性问题。
- 已思考：答案上方渲染「已深度思考（用时 N 秒）」摘要行（灰、小字）。思维链正文需要后端提供
  `reasoning_content`（当前 OpenAPI/SSE 契约未含），故折叠面板暂不落地，先以摘要行表达完成态与耗时。
- 最终答案保持高对比、正体，是视觉主层级；推理链始终处于从属位置。
- 对应 src：`src/shared/ui/chat/message-list`（`thinkingSeconds` 秒级计时 + `finishThinkingProgress`
  落库耗时）、`chat-message.model.ts` （`formatThinkingDoneLabel` 完成态文案）。

## 底部弹层与输入区分层（避免遮挡 composer）

分层模型（自下而上）：

1. 内容层：消息列表 / 入口面板
2. 输入层：composer（吸底）
3. 遮罩层：mask
4. 弹层：sheet / picker

规则：

- 底部弹层统一挂载到页面根（`chat-detail-page` 或统一 PopupHost），不要挂在可滚动的
  `chat-message-list` / 入口面板内部，避免 `position: fixed` 被裁剪或层级错乱。
- 遮罩必须覆盖输入区：弹层打开期间输入区不可交互；composer 及其语音遮罩 `z-index: 30`
  必须低于弹层遮罩与面板。
- 模态类（消息 ActionSheet、确认弹窗）：全屏遮罩 + 底部面板，输入区被遮罩压暗，视觉上只有一层，不出现「面板 + 输入区」双层叠影。
- 输入联动类（入口表单 select/cascader、未来附件/表情面板）：停靠式——面板贴composer 顶部展开，输入区上推且始终可见、不被覆盖（ChatGPT/Perplexity 选择器形态）。实现上让面板
  `bottom = composer 高度`，或让面板作为 composer 上方兄弟在 flex 列中占位。

对应 src：

- ActionSheet：`src/shared/ui/chat/message-list/views/ChatMessageListView.tsx` （Taroify
  ActionSheet 建议上移到页面根 PopupHost 并显式指定 z-index）。
- cascader：`src/shared/ui/cascader-field`（新增
  `variant='inline'`，聊天表单内联展开，面板随表单上移、不覆盖输入区；`ChatCascadeField`
  已切换为 inline）。
- composer：`src/shared/ui/chat/composer`（语音遮罩 `z-index: 30` 纳入统一层级令牌）。
