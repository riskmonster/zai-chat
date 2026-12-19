import { createStore, type StoreApi } from 'zustand'

import type { ChatMessage } from '../models/chat-message.model'
import { CHAT_THINKING, thinkingPercentForElapsed } from '../models/chat-message.model'

interface ChatMessageListState {
  isMessageSheetOpen: boolean
  activeMessage: ChatMessage | null
  isFollowingLatest: boolean
  thinkingAnchorAt: number
  thinkingPercent: number
  openMessageSheet: (message: ChatMessage) => void
  closeMessageSheet: () => void
  setFollowingLatest: (following: boolean) => void
  startThinkingProgress: () => void
  tickThinkingProgress: () => void
}

export function createChatMessageListStore(): StoreApi<ChatMessageListState> {
  return createStore<ChatMessageListState>()((set) => ({
    isMessageSheetOpen: false,
    activeMessage: null,
    isFollowingLatest: true,
    thinkingAnchorAt: 0,
    thinkingPercent: CHAT_THINKING.initialPercent,
    openMessageSheet: (activeMessage) => {
      set({ activeMessage, isMessageSheetOpen: true })
    },
    closeMessageSheet: () => {
      set({ isMessageSheetOpen: false })
    },
    setFollowingLatest: (isFollowingLatest) => {
      set({ isFollowingLatest })
    },
    startThinkingProgress: () => {
      set({
        thinkingAnchorAt: Date.now(),
        thinkingPercent: CHAT_THINKING.initialPercent,
      })
    },
    tickThinkingProgress: () => {
      set((state) => ({
        thinkingPercent: thinkingPercentForElapsed(Date.now() - state.thinkingAnchorAt),
      }))
    },
  }))
}
