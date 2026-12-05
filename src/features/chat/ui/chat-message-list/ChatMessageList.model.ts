import type { ChatMessageView } from '../../model/chat-view-model'

export interface ChatMessageListProps {
  messages: ChatMessageView[]
  isLoading: boolean
  canRetry: boolean
  errorMessage: string | null
  onRetry: () => void
  onSelectSuggestion: (prompt: string) => void
}

export interface ChatMessageListModel {
  messages: ChatMessageView[]
  isLoading: boolean
  isEmpty: boolean
  canRetry: boolean
  errorMessage: string
  dateLabel: string
  latestAssistantId: string | null
}

export interface ChatMessageListActions {
  handleRetry: () => void
  handleCopy: (text: string) => void
  handleSelectSuggestion: (prompt: string) => void
}

export const CHAT_MESSAGE_LIST_COPY = {
  title: '有什么想聊的？',
  emptyDescription: '直接提问，或从下面的问题开始。',
  thinking: '正在思考',
  streamingCursor: '▍',
  copied: '已复制',
  copyFailed: '复制失败',
  retry: '重新生成',
  retryFallback: '生成未完成，请重试',
  copy: '复制',
} as const

export const CHAT_MESSAGE_SKELETON_ROWS = [0, 1, 2] as const
