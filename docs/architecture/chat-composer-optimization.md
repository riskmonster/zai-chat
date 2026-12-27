# 聊天输入栏（composer）深度口径分析与优化方案

> 状态：**已实施**（C1-C6 全部落地，见第 4 节实施清单）。范围：`src/shared/ui/chat/composer/**`
> 及其在 `Chat`/`chat-detail` 的接线。

## 1. 现状链路（证据）

### 1.1 组件结构

```
chat-detail-view.tsx
  └─ <Chat composerProps={...} />            src/shared/ui/chat/Chat.tsx
       └─ useChat() 拆分 listProps/composerProps   src/shared/ui/chat/hooks/useChat.ts
            └─ <ChatView>                     src/shared/ui/chat/views/ChatView.tsx
                 ├─ <ChatMessageList />       （flex-1 滚动区）
                 └─ <ChatComposer>            （吸底、flex-shrink:0、SafeArea bottom）
                      ├─ useChatComposer     hooks/useChatComposer.ts（~300 行）
                      │    └─ createChatComposerStore（zustand 实例 store）
                      └─ ChatComposerView    views/ChatComposerView.tsx
```

- 布局：`.chat` 为 `flex column`，message-list 占满剩余高度、composer 天然吸底（非
  `position:fixed`），键盘顶起由小程序 `adjust-position` + `Textarea cursorSpacing=24`
  承担——**此结构已是移动端正确范式，保留**。
- 能力面：文字输入（autoHeight textarea，max-height 160px，maxlength
  15000，字数阈值 14000 才显示计数）、语音按住说话（微信范式：上滑取消、时长≥600ms、60s 上限、录音遮罩卡片）、发送/停止切换、composerNotice 错误条。

### 1.2 「上传文件」残留清单（待清理）

文件上传主链路（`domains/files`、`/files/*`、附件渲染）已在前序删除，但 composer 内仍保留**文档选择入口**——它已改名为「文档翻译」语义，但 UI 上仍是输入栏左侧的
`+` 圆形按钮，用户口径认为这属于旧上传链路渲染：

| 位置                                                       | 残留                                                                                      |
| ---------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `composer/models/chat-composer.model.ts`                   | `onPickDocument` prop、`hasDocumentPicker`、`handlePickDocument`、`pickDocumentAria` copy |
| `composer/hooks/useChatComposer.ts`                        | `handlePickDocument`（含 generating toast 兜底）、`hasDocumentPicker` 派生                |
| `composer/views/ChatComposerView.tsx`                      | `renderPickDocumentButton()` + `plusIcon` 导入                                            |
| `shared/ui/chat/models/chat.model.ts` + `hooks/useChat.ts` | `ChatProps.onPickDocument` → composerProps 透传                                           |
| `pages/chat/views/chat-detail-view.tsx`                    | `onPickDocument={actions.handleTranslateDocument}`                                        |
| `src/assets/icons/plus.svg`                                | 仅被该按钮引用，删除后成孤儿资源                                                          |

真实业务语义：点击 → `pickTranslationFile()`（`Taro.chooseMessageFile`）→
`translationService.uploadDocument` 直传即建翻译任务，任务卡片渲染在
`listFooter`。**该能力本身不能删，只需把入口迁出 composer。**

### 1.3 其他口径问题

- **草稿注入双轨**：`initialDraft`（store 构造初值，来自 `entry.prompt` 路由参数）与
  `draftSeed`（`{text, seq}` effect 注入，来自引导步骤点击）并存，语义重叠。
- **发送/停止为文字 pill Button**（「发送」「停止」），21st/主流范式为圆形 icon 按钮，输入区更紧凑。
- **布局无最大宽度约束**：H5/宽屏下输入栏通栏铺开，移动端范式应限宽居中（参考 21st Input Bar
  `max-w-[420px] mx-auto`）。
- **`isMinimal` 语义隐晦**：`isSkillEntry` 时隐藏语音切换但保留文档按钮，命名未表达真实意图。

## 2. 外部范式调研

### 2.1 21st MCP 检索结果

- **Input Bar (id 12399, Agent Elements)**：已拉取源码。要点：`rounded-[16px]`
  卡片容器包裹 textarea+操作区；textarea auto-resize 上限 ~120px；send/stop 为
  **圆形 icon 按钮**（streaming 时 stop 方块、typing 时主色圆钮）；attachment
  chips 区在卡片顶部（本项目正要移除，不采纳）；`max-w-[420px] mx-auto` 限宽。
- **AI Voice Input (id 1451, Kokonut
  UI)**：今日免费额度已用完，未取到源码——标注「未经验证」。其缩略图描述为「animated visualizer +
  recording timer」，与现有按住说话遮罩卡片同构。
- 其余候选（Ai chat input / AI Chat Input / Metal Prompt
  Bar）均为 Web 端 React+Tailwind 件，只提供布局灵感，不能直接落 Taro。

### 2.2 移动端聊天输入最佳实践（微信/主流 IM 共识）

1. 输入区为**单一卡片**：左侧模式切换（语音/键盘）、中间自适应输入框、右侧圆形发送/停止钮；生成中发送位变停止位。
2. 语音=按住说话全屏遮罩态（已有，符合微信范式），文本=键盘态。
3. 吸底 + SafeArea；键盘弹起由系统 adjust-position 处理，输入框 `cursorSpacing` 留白防遮挡。
4. 附件/工具入口放在输入区**之外**（如会话页头部或更多面板），不与核心输入争焦点。
5. 长文折叠计数、草稿可恢复为加分项（非必需）。

## 3. 优化方案

### 3.1 变更 A：composer 收敛为纯文字+语音（必做）

**删除面**

- `ChatComposerProps.onPickDocument`、model/actions 中
  `hasDocumentPicker`/`handlePickDocument`、View 中 `renderPickDocumentButton` 与 `plusIcon`
  引用、`CHAT_COMPOSER_COPY.pickDocumentAria`。
- `ChatProps.onPickDocument`、`useChat` 透传、`chat-detail-view` 的 `onPickDocument` 传参。
- `src/assets/icons/plus.svg`（确认无其他引用后删除）。

**迁移面（文档翻译入口）** `handleTranslateDocument` 逻辑本身不动，入口改为以下之一（推荐 ①）：

| 方案               | 做法                                                                                         | 评价                                   |
| ------------------ | -------------------------------------------------------------------------------------------- | -------------------------------------- |
| ① 消息列表头部槽位 | `ChatMessageList` 新增 `listHeader` prop，`chat-detail-view` 在标题行放「文档翻译」icon 按钮 | 与输入区零耦合；会话中随时可用；改动小 |
| ② 空态引导区       | `ChatEntryGuide` capabilities 区加「文档翻译」chip，点击触发                                 | 仅新会话可见，中途翻译不可达——不满足   |
| ③ 独立悬浮按钮     | 右下角 FAB                                                                                   | 遮挡消息、非常规，否决                 |

### 3.2 变更 B：composer 视觉对齐 21st Input Bar 范式（建议）

- 外层 `.chat-composer` 增加 `max-width`（H5/宽屏限宽 720px 居中；小程序全宽不变），内容区 `padding`
  统一为 `--app-space-*` token。
- 发送/停止从文字 pill 改为**圆形 icon Button**（`shape='round'` + send/stop svg 图标，新增
  `src/assets/icons/send.svg`、`stop.svg`；streaming=stop 方块、可发送=primary 实心、不可发送=muted 禁用态常显或按现状隐藏——建议**常显禁用态**，减少布局跳动）。
- 语音切换与键盘切换保留现有 mic icon + 「键盘」文字切换，尺寸与圆形发送钮对齐（72px 热区不变）。
- 输入框卡片化：`.chat-composer__field`
  已是圆角底色块，保持；可选把语音切换钮收入卡片左内边距（微信范式），作为二期。

### 3.3 变更 C：草稿注入双轨收敛（建议）

- 保留 `draftSeed {text, seq}` 作为唯一外部注入通道；`initialDraft`
  仅作 store 构造初值（等价于一次性 seed），文档注明二者边界，或将 `initialPrompt` 在
  `useChatDetailPage` 侧统一走 `draftSeed`（seq=0）注入，composer 侧删除 `initialDraft`
  prop——推荐后者，单一事实源。

### 3.4 变更 D：命名与状态语义（顺手）

- `isMinimal` → `isVoiceDisabled`（真实语义=隐藏语音切换），同步 `ChatProps`/model/copy。
- `ChatComposerMode`/`composerMode` 保留；voice 录音状态机（start/move/end/cancel +
  RecorderManager）逻辑成熟，不动。

## 4. 实施清单（批准后执行）

| #   | 项                                                             | 文件                                                                                    |
| --- | -------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| C1  | 删 composer 文档选择链路（props/model/actions/view/copy/icon） | composer 5 文件 + chat.model.ts + useChat.ts                                            |
| C2  | `listHeader` 插槽 + 「文档翻译」入口迁移                       | message-list props/view、chat-detail-view、chat-detail-page.model                       |
| C3  | 发送/停止圆形 icon 化 + 限宽布局                               | ChatComposerView、composer.scss、新增 send/stop svg                                     |
| C4  | draft 注入单轨化                                               | useChatDetailPage、chat-detail-page.model、composer props                               |
| C5  | `isMinimal`→`isVoiceDisabled` 改名                             | chat.model/useChat/composer 链路 + isSkillEntry 调用点                                  |
| C6  | 测试更新                                                       | chat-stores.test、chat-controller.test、useChatDetailPage.test、composer 相关 view 测试 |

## 5. 验证门禁

- `pnpm typecheck` / `pnpm lint` / `pnpm format:check`
- `pnpm test:run`（composer store、controller、detail-page 用例更新）
- `pnpm contract:check`（无契约面变更，预期零 diff）
- 微信开发者工具人工回归：文字发送、语音按住/上滑取消、生成中停止、文档翻译入口可达、键盘顶起不遮挡

## 6. 不做的事

- 不引入附件 chips、图片预览、表情面板（上传链路已整体删除）。
- 不改 SSE/run 状态机、不动 `chat-composer.store` 状态字段（仅按 C4/C5 调 prop 层）。
- 不动后端任何契约。
