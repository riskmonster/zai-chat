import type { ConversationListModel, ConversationView } from '@/features/chat/public'

interface ChatListPageModel extends ConversationListModel {
  query: string
  /** 已加载完成且关键词无结果 */
  isSearchEmpty: boolean
  /** 已加载完成且无任何会话（无关键词） */
  isListEmpty: boolean
}

interface ChatListPageActions {
  startNewConversation: (prompt?: string) => void
  openHistoryConversation: (conversationId: string) => void
  manageConversation: (conversation: ConversationView) => void
  reloadConversations: () => void
  updateQuery: (query: string) => void
}

export interface ChatListPageController {
  model: ChatListPageModel
  actions: ChatListPageActions
}

export function matchesConversationQuery(conversation: ConversationView, query: string): boolean {
  const keyword = query.trim().toLowerCase()
  if (keyword === '') {
    return true
  }
  return [conversation.title, conversation.preview].some((text) =>
    text.toLowerCase().includes(keyword),
  )
}

export function filterConversations(
  conversations: readonly ConversationView[],
  query: string,
): ConversationView[] {
  return conversations.filter((conversation) => matchesConversationQuery(conversation, query))
}

export const CHAT_LIST_PAGE_COPY = {
  searchPlaceholder: '搜索会话',
  searchEmptyText: '没有找到相关会话',
  emptyTitle: '还没有会话记录',
  emptyHint: '开始你的第一段对话',
  conversationUnit: '个会话',
  loading: '正在同步会话...',
  retry: '重试',
  manageTitle: '管理会话',
  renameAction: '重命名',
  deleteAction: '删除',
  renameTitle: '重命名会话',
  renamePlaceholder: '输入新的会话名称',
  deleteTitle: '删除会话？',
  deleteMessage: '删除后将无法恢复，该会话的消息记录会保留但不再展示。',
  confirmDelete: '删除',
  cancel: '取消',
  manageFailed: '操作失败，请重试',
} as const

export const CHAT_LIST_SKELETON_ROWS = [0, 1, 2] as const
