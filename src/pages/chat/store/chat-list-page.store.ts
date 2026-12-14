import { createStore, type StoreApi } from 'zustand'

import type { ChatListPrefs } from '../models/chat-list-page.model'

interface ChatListPageState {
  searchQuery: string
  setSearchQuery: (searchQuery: string) => void
  expandedConversationId: string | null
  setExpandedConversationId: (conversationId: string | null) => void
  pinnedConversationIds: string[]
  unreadConversationIds: string[]
  hiddenConversationIds: string[]
  isLoadingMoreConversations: boolean
  setIsLoadingMoreConversations: (isLoadingMore: boolean) => void
  togglePinnedConversationId: (conversationId: string) => void
  setConversationUnread: (conversationId: string, unread: boolean) => void
  hideConversationId: (conversationId: string) => void
  restoreConversationId: (conversationId: string) => void
  forgetConversationId: (conversationId: string) => void
  hydrateChatListPrefs: (prefs: ChatListPrefs) => void
}

function withoutId(ids: readonly string[], conversationId: string): string[] {
  return ids.filter((id) => id !== conversationId)
}

export function createChatListPageStore(): StoreApi<ChatListPageState> {
  return createStore<ChatListPageState>()((set, get) => ({
    searchQuery: '',
    setSearchQuery: (searchQuery) => {
      set({ searchQuery })
    },
    expandedConversationId: null,
    setExpandedConversationId: (conversationId) => {
      set({ expandedConversationId: conversationId })
    },
    pinnedConversationIds: [],
    unreadConversationIds: [],
    hiddenConversationIds: [],
    isLoadingMoreConversations: false,
    setIsLoadingMoreConversations: (isLoadingMore) => {
      set({ isLoadingMoreConversations: isLoadingMore })
    },
    togglePinnedConversationId: (conversationId) => {
      const pinned = get().pinnedConversationIds
      set({
        pinnedConversationIds: pinned.includes(conversationId)
          ? withoutId(pinned, conversationId)
          : [...pinned, conversationId],
      })
    },
    setConversationUnread: (conversationId, unread) => {
      const unreadIds = get().unreadConversationIds
      if (unreadIds.includes(conversationId) === unread) {
        return
      }
      set({
        unreadConversationIds: unread
          ? [...unreadIds, conversationId]
          : withoutId(unreadIds, conversationId),
      })
    },
    hideConversationId: (conversationId) => {
      const state = get()
      set({
        pinnedConversationIds: withoutId(state.pinnedConversationIds, conversationId),
        unreadConversationIds: withoutId(state.unreadConversationIds, conversationId),
        hiddenConversationIds: state.hiddenConversationIds.includes(conversationId)
          ? state.hiddenConversationIds
          : [...state.hiddenConversationIds, conversationId],
        expandedConversationId:
          state.expandedConversationId === conversationId ? null : state.expandedConversationId,
      })
    },
    restoreConversationId: (conversationId) => {
      set({ hiddenConversationIds: withoutId(get().hiddenConversationIds, conversationId) })
    },
    forgetConversationId: (conversationId) => {
      const state = get()
      set({
        pinnedConversationIds: withoutId(state.pinnedConversationIds, conversationId),
        unreadConversationIds: withoutId(state.unreadConversationIds, conversationId),
        hiddenConversationIds: withoutId(state.hiddenConversationIds, conversationId),
        expandedConversationId:
          state.expandedConversationId === conversationId ? null : state.expandedConversationId,
      })
    },
    hydrateChatListPrefs: (prefs) => {
      set({
        pinnedConversationIds: [...prefs.pinnedConversationIds],
        unreadConversationIds: [...prefs.unreadConversationIds],
        hiddenConversationIds: [...prefs.hiddenConversationIds],
      })
    },
  }))
}
