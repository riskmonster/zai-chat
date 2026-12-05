import { CHAT_STARTERS, type ConversationListModel } from '@/features/chat/public'

interface ChatListPageActions {
  startNewConversation: (prompt?: string) => void
  openHistoryConversation: (conversationId: string) => void
  reloadConversations: () => void
}

export interface ChatListPageController {
  model: ConversationListModel
  suggestions: readonly string[]
  actions: ChatListPageActions
}

export const CHAT_LIST_PAGE_COPY = {
  brand: '小翟 AI',
  title: '今天想聊什么？',
  description: '从一个问题开始，历史对话会自动保存在这里。',
  startConversation: '新对话',
  recentConversations: '最近对话',
  conversationUnit: '个会话',
  loading: '正在同步会话...',
  retry: '重试',
} as const

export const CHAT_LIST_SKELETON_ROWS = [0, 1, 2] as const

export { CHAT_STARTERS }
