import type { ConversationListModel, ConversationView } from './chat-view-model'

interface ChatListPageModel extends ConversationListModel {
  query: string
  /** 会话列表触底加载进行中（区别于首屏 loading 骨架屏） */
  isLoadingMoreConversations: boolean
  /** 已加载完成且关键词无结果 */
  isSearchEmpty: boolean
  /** 已加载完成且无任何可见会话（无关键词、不含已隐藏） */
  isListEmpty: boolean
  /** 当前展开右滑操作区的会话 id；同一时刻至多一个 */
  expandedConversationId: string | null
  pinnedConversationIds: readonly string[]
  unreadConversationIds: readonly string[]
  /** 已隐藏但仍在本地列表中的会话（用于恢复入口） */
  hiddenConversations: readonly ConversationView[]
}

interface ChatListPageActions {
  startNewConversation: (prompt?: string) => void
  openHistoryConversation: (conversationId: string) => void
  manageConversation: (conversation: ConversationView) => void
  reloadConversations: () => void
  loadMoreConversations: () => void
  updateQuery: (query: string) => void
  toggleConversationSwipe: (conversationId: string) => void
  collapseConversationSwipe: () => void
  togglePinnedConversation: (conversationId: string) => void
  setConversationUnread: (conversationId: string, unread: boolean) => void
  hideConversation: (conversation: ConversationView) => void
  restoreConversation: (conversationId: string) => void
  openHiddenConversations: () => void
  deleteConversation: (conversation: ConversationView) => void
}

export interface ChatListPageController {
  model: ChatListPageModel
  actions: ChatListPageActions
}

export const CONVERSATION_SWIPE_ACTION_ID = {
  togglePin: 'toggle-pin',
  toggleUnread: 'toggle-unread',
  hide: 'hide',
  delete: 'delete',
} as const

type ConversationSwipeActionId =
  (typeof CONVERSATION_SWIPE_ACTION_ID)[keyof typeof CONVERSATION_SWIPE_ACTION_ID]

type ConversationActionTone = 'neutral' | 'danger'

export interface ConversationSwipeAction {
  id: ConversationSwipeActionId
  label: string
  tone: ConversationActionTone
}

export function buildConversationSwipeActions(input: {
  isPinned: boolean
  isUnread: boolean
}): readonly ConversationSwipeAction[] {
  return [
    {
      id: CONVERSATION_SWIPE_ACTION_ID.togglePin,
      label: input.isPinned ? '取消置顶' : '置顶',
      tone: 'neutral',
    },
    {
      id: CONVERSATION_SWIPE_ACTION_ID.toggleUnread,
      label: input.isUnread ? '标为已读' : '标为未读',
      tone: 'neutral',
    },
    { id: CONVERSATION_SWIPE_ACTION_ID.hide, label: '不显示', tone: 'neutral' },
    { id: CONVERSATION_SWIPE_ACTION_ID.delete, label: '删除', tone: 'danger' },
  ]
}

/** 会话列表本地偏好（置顶/未读/隐藏），按用户维度持久化到本机存储 */
export interface ChatListPrefs {
  pinnedConversationIds: readonly string[]
  unreadConversationIds: readonly string[]
  hiddenConversationIds: readonly string[]
}

const EMPTY_CHAT_LIST_PREFS: ChatListPrefs = {
  pinnedConversationIds: [],
  unreadConversationIds: [],
  hiddenConversationIds: [],
}

function toIdList(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return []
  }
  return [
    ...new Set(value.filter((item): item is string => typeof item === 'string' && item.length > 0)),
  ]
}

export function parseChatListPrefs(value: unknown): ChatListPrefs {
  if (typeof value !== 'object' || value === null) {
    return EMPTY_CHAT_LIST_PREFS
  }
  const record = value as Record<string, unknown>
  return {
    pinnedConversationIds: toIdList(record.pinnedConversationIds),
    unreadConversationIds: toIdList(record.unreadConversationIds),
    hiddenConversationIds: toIdList(record.hiddenConversationIds),
  }
}

export interface ConversationListDisplay {
  /** 可见会话：已剔除隐藏项，置顶会话排在前部（组内保持原有时间序） */
  conversations: ConversationView[]
  /** 被隐藏的会话（保持原有顺序），供恢复入口使用 */
  hiddenConversations: ConversationView[]
}

export function organizeConversationViews(
  conversations: readonly ConversationView[],
  prefs: ChatListPrefs,
): ConversationListDisplay {
  const pinnedIds = new Set(prefs.pinnedConversationIds)
  const hiddenIds = new Set(prefs.hiddenConversationIds)
  const visible = conversations.filter((conversation) => !hiddenIds.has(conversation.id))
  return {
    conversations: [
      ...visible.filter((conversation) => pinnedIds.has(conversation.id)),
      ...visible.filter((conversation) => !pinnedIds.has(conversation.id)),
    ],
    hiddenConversations: conversations.filter((conversation) => hiddenIds.has(conversation.id)),
  }
}

function matchesConversationQuery(conversation: ConversationView, query: string): boolean {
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
  loadMoreFailed: '加载失败，请重试',
  hiddenEntryTitle: '已隐藏的会话',
  hiddenEntryHint: '点击恢复被隐藏的会话',
  hideToast: '已从列表隐藏',
  restoreToast: '已取消隐藏',
} as const

export const CHAT_LIST_SKELETON_ROWS = [0, 1, 2] as const
