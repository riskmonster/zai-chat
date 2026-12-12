import { createStore, type StoreApi } from 'zustand'

interface ChatListPageState {
  searchQuery: string
  setSearchQuery: (searchQuery: string) => void
}

export function createChatListPageStore(): StoreApi<ChatListPageState> {
  return createStore<ChatListPageState>()((set) => ({
    searchQuery: '',
    setSearchQuery: (searchQuery) => {
      set({ searchQuery })
    },
  }))
}
