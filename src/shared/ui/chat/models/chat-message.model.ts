import type { ChatRender } from './chat-content.model'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  /** 纯文本投影：用户消息正文 / 助手消息兜底文案（复制、无障碍、预览用） */
  text: string
  /** 结构化渲染载荷；存在时助手消息按类型渲染 */
  render?: ChatRender | undefined
  /** 气泡内底部小字时间 */
  timeLabel?: string | undefined
  /** 消息上方日期分隔文案；仅每日首条设置 */
  dayLabel?: string | undefined
  isThinking?: boolean | undefined
  isStreaming?: boolean | undefined
  /** 思考态阶段文案；缺省回退 CHAT_MESSAGE_LIST_COPY.thinking */
  activityLabel?: string | undefined
  /** 思考完成后的耗时（秒）；存在且大于 0 时渲染「已深度思考（用时 N 秒）」 */
  thinkingSeconds?: number | undefined
  /** 气泡下方状态文案，如「已停止」「生成失败」 */
  stateLabel?: string | null | undefined
  isErrorState?: boolean | undefined
  /** 答后追问建议 chips（后端 content.suggestions 下发）；仅 assistant 消息 */
  suggestions?: readonly string[] | undefined
}

export interface ChatMessageView extends ChatMessage {
  showAvatar: boolean
  layoutMode: ChatMessageLayoutMode
}

export type ChatMessageLayoutMode = 'bubble' | 'document'

export function resolveChatMessageLayoutMode(
  message: Pick<ChatMessage, 'role' | 'render'>,
): ChatMessageLayoutMode {
  return message.role === 'assistant' && message.render !== undefined ? 'document' : 'bubble'
}

export interface ChatMessageAction {
  id: string
  label: string
}

export const CHAT_MESSAGE_LIST_COPY = {
  assistantName: 'AI 助手',
  thinking: '正在思考',
  thinkingDone: '已深度思考',
  jumpToLatest: '回到最新',
  messageSheetTitle: '消息操作',
  cancel: '取消',
} as const

export const CHAT_THINKING = {
  /** 思考时长刷新周期：秒级计时，不用假百分比 */
  tickMs: 1000,
  /** 思考完成后的最短展示时长，避免出现 0 秒 */
  minDoneSeconds: 1,
} as const

export const CHAT_SKELETON_ROWS = [0, 1, 2] as const

/** 「已深度思考（用时 N 秒）」完成态文案；秒数向下取整并保底 */
export function formatThinkingDoneLabel(seconds: number): string {
  const normalized = Math.max(CHAT_THINKING.minDoneSeconds, Math.floor(seconds))
  return `${CHAT_MESSAGE_LIST_COPY.thinkingDone}（用时 ${String(normalized)} 秒）`
}
