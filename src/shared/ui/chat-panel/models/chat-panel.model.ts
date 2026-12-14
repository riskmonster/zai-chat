import type { ReactNode } from 'react'

export type ChatPanelRunState = 'idle' | 'submitting' | 'running' | 'stopping'

export interface ChatPanelMarkdownBlock {
  type: 'markdown'
  text: string
}

export interface ChatPanelCardBlock {
  type: 'card'
  title: string
  body: string
}

export interface ChatPanelListBlock {
  type: 'list'
  items: string[]
}

export interface ChatPanelTableBlock {
  type: 'table'
  columns: string[]
  rows: string[][]
}

export interface ChatPanelSourceBlock {
  type: 'source'
  title: string
  url: string
  snippet: string
}

export type ChatPanelBlock =
  | ChatPanelMarkdownBlock
  | ChatPanelCardBlock
  | ChatPanelListBlock
  | ChatPanelTableBlock
  | ChatPanelSourceBlock

export type ChatPanelFormFieldType = 'text' | 'textarea' | 'select' | 'number'

export interface ChatPanelFormField {
  key: string
  label: string
  type: ChatPanelFormFieldType
  required: boolean
  options?: string[]
}

export type ChatPanelRender =
  | { kind: 'markdown'; text: string }
  | { kind: 'table'; columns: string[]; rows: string[][] }
  | {
      kind: 'form'
      title?: string
      submitLabel?: string
      fields: readonly ChatPanelFormField[]
    }
  | { kind: 'blocks'; blocks: readonly ChatPanelBlock[] }
  | { kind: 'doc'; blocks: readonly ChatPanelBlock[] }

export interface ChatPanelMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  /** 结构化渲染载荷；存在时助手气泡按类型渲染，text 作为纯文本投影兜底 */
  render?: ChatPanelRender | undefined
  /** 气泡内底部小字时间 */
  timeLabel?: string | undefined
  /** 渲染在该消息上方的日期分隔文案；仅每日首条设置 */
  dayLabel?: string | undefined
  isThinking?: boolean | undefined
  isStreaming?: boolean | undefined
  /** 思考态阶段文案；缺省回退 CHAT_PANEL_COPY.thinking */
  activityLabel?: string | undefined
  /** 气泡下方状态文案，如「已停止」「生成失败」 */
  stateLabel?: string | null | undefined
  isErrorState?: boolean | undefined
}

interface ChatPanelToolAction {
  id: string
  label: string
  subname?: string | undefined
}

export interface ChatPanelMessageAction {
  id: string
  label: string
}

export interface ChatPanelInputEvent {
  detail: {
    value: string
  }
}

export type ChatPanelComposerMode = 'text' | 'voice'

export interface ChatPanelAttachment {
  id: string
  label: string
  kind?: string | undefined
  /** 图片类附件的预览地址（小程序临时路径或网络地址） */
  thumbUrl?: string | undefined
}

interface ChatPanelTouchPoint {
  clientY: number
}

export interface ChatPanelTouchEvent {
  touches?: readonly ChatPanelTouchPoint[] | undefined
}

export interface ChatPanelScrollEvent {
  detail: {
    scrollTop: number
  }
}

export interface ChatPanelActionSheetAction {
  value?: unknown
}

export interface ChatPanelProps {
  messages: readonly ChatPanelMessage[]
  runState?: ChatPanelRunState | undefined
  isLoading?: boolean | undefined
  placeholder?: string | undefined
  initialDraft?: string | undefined
  /** 消息区顶部的提示条（错误/通知），业务方注入 */
  notice?: ReactNode
  /** 消息列表末尾的附加内容（如失败重试条），业务方注入 */
  listFooter?: ReactNode
  /** 无消息时的欢迎区，业务方注入 */
  emptyContent?: ReactNode
  /** 输入栏上方的上下文条（如已选技能），业务方注入 */
  contextBar?: ReactNode
  /** 「+」按钮展开的动作面板项；与 toolsPanel 二选一，toolsPanel 优先 */
  toolActions?: readonly ChatPanelToolAction[] | undefined
  /** 「+」按钮展开的自定义面板内容（微信式底部面板），业务方注入 */
  toolsPanel?: ReactNode | undefined
  /** 输入框上方的附件/上下文 chips */
  attachments?: readonly ChatPanelAttachment[] | undefined
  /** 语音消息回调：按住说话松开且时长达标时触发，参数为时长毫秒 */
  onVoiceSubmit?: ((durationMs: number) => void) | undefined
  onRemoveAttachment?: ((attachmentId: string) => void) | undefined
  /** 长按消息返回的操作项；缺省返回空数组 */
  resolveMessageActions?:
    ((message: ChatPanelMessage) => readonly ChatPanelMessageAction[]) | undefined
  /** 输入栏下方的错误/提示文案 */
  composerNotice?: string | undefined
  /** 输入栏底部的免责说明，缺省不渲染 */
  disclaimer?: string | undefined
  onSubmit: (text: string) => boolean | undefined | Promise<boolean | undefined>
  onStop?: (() => void) | undefined
  onToolAction?: ((actionId: string) => void) | undefined
  onMessageAction?: ((messageId: string, actionId: string) => void) | undefined
  className?: string | undefined
}

export interface ChatPanelMessageView extends ChatPanelMessage {
  showAvatar: boolean
}

interface ChatPanelModel {
  messages: readonly ChatPanelMessageView[]
  isLoading: boolean
  isEmpty: boolean
  notice: ReactNode
  listFooter: ReactNode
  emptyContent: ReactNode
  contextBar: ReactNode
  composerNotice: string | undefined
  disclaimer: string | undefined
  runState: ChatPanelRunState
  isRunning: boolean
  isStopping: boolean
  isSubmitting: boolean
  draft: string
  placeholder: string
  canUseTools: boolean
  canSubmit: boolean
  shouldShowCount: boolean
  scrollIntoView: string
  showJumpToLatest: boolean
  isToolSheetOpen: boolean
  isMessageSheetOpen: boolean
  activeMessage: ChatPanelMessage | null
  messageActions: readonly ChatPanelMessageAction[]
  toolActions: readonly ChatPanelToolAction[]
  toolSheetActions: readonly { name: string; subname?: string; value: string }[]
  messageSheetActions: readonly { name: string; value: string }[]
  toolsPanel: ReactNode | undefined
  isToolPanelOpen: boolean
  hasToolPanel: boolean
  attachments: readonly ChatPanelAttachment[]
  composerMode: ChatPanelComposerMode
  isVoiceRecording: boolean
  isVoiceCancelHint: boolean
  voiceElapsedSeconds: number
  /** 思考态进度条百分比（0-90 封顶的缓动假进度） */
  thinkingPercent: number
  className: string
}

interface ChatPanelActions {
  handleInput: (event: ChatPanelInputEvent) => void
  handlePrimaryAction: () => void
  handleToggleTools: () => void
  handleToolSheetClose: () => void
  handleToggleVoiceMode: () => void
  handleVoiceTouchStart: (event: ChatPanelTouchEvent) => void
  handleVoiceTouchMove: (event: ChatPanelTouchEvent) => void
  handleVoiceTouchEnd: () => void
  handleVoiceTouchCancel: () => void
  handleRemoveAttachment: (attachmentId: string) => void
  handleToolActionSelect: (action: ChatPanelActionSheetAction) => void
  handleMessageLongPress: (message: ChatPanelMessage) => void
  handleMessageSheetClose: () => void
  handleMessageActionSelect: (action: ChatPanelActionSheetAction) => void
  handleScroll: (event: ChatPanelScrollEvent) => void
  jumpToLatest: () => void
}

export interface ChatPanelController {
  model: ChatPanelModel
  actions: ChatPanelActions
}

export const CHAT_PANEL_SKELETON_ROWS = [0, 1, 2] as const

export const CHAT_PANEL_COPY = {
  thinking: '正在思考',
  sendAria: '发送消息',
  stopAria: '停止生成',
  toolAria: '更多功能',
  jumpToLatest: '回到最新',
  toolSheetTitle: '选择操作',
  messageSheetTitle: '消息操作',
  cancel: '取消',
  toolUnavailable: '该能力将在后续版本开放',
  generating: '当前正在生成，请先停止',
  sendLabel: '发送',
  stopLabel: '停止',
  inputPlaceholder: '输入消息',
  holdToTalk: '按住 说话',
  voiceRelease: '松开 发送',
  voiceCancel: '松开取消',
  voiceTooShort: '说话时间太短',
  voiceToggleAria: '切换语音输入',
  keyboardToggleAria: '切换键盘输入',
  removeAttachmentAria: '移除附件',
  maxLength: 2000,
  charCountThreshold: 1800,
} as const

export const CHAT_PANEL_VOICE = {
  cancelDistancePx: 80,
  minDurationMs: 600,
  tickMs: 250,
} as const

export const CHAT_PANEL_THINKING = {
  initialPercent: 10,
  maxPercent: 90,
  tickMs: 600,
  /** 缓动时间常数：percent = max - (max-initial) * e^(-elapsed/tau) */
  tauMs: 4000,
} as const

/** 思考态假进度：随耗时指数缓动逼近 maxPercent，封顶避免展示假完成感 */
export function thinkingPercentForElapsed(elapsedMs: number): number {
  if (elapsedMs <= 0) {
    return CHAT_PANEL_THINKING.initialPercent
  }
  const span = CHAT_PANEL_THINKING.maxPercent - CHAT_PANEL_THINKING.initialPercent
  const percent =
    CHAT_PANEL_THINKING.maxPercent - span * Math.exp(-elapsedMs / CHAT_PANEL_THINKING.tauMs)
  return percent >= CHAT_PANEL_THINKING.maxPercent - 0.5 ? CHAT_PANEL_THINKING.maxPercent : percent
}
