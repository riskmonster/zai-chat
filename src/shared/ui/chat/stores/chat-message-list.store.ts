import { createStore, type StoreApi } from 'zustand'

import type { ChatMessage } from '../models/chat-message.model'
import { CHAT_THINKING } from '../models/chat-message.model'

interface ChatMessageListState {
  isMessageSheetOpen: boolean
  activeMessage: ChatMessage | null
  isFollowingLatest: boolean
  thinkingAnchorAt: number
  thinkingSeconds: number
  thinkingDurations: Record<string, number>
  openMessageSheet: (message: ChatMessage) => void
  closeMessageSheet: () => void
  setFollowingLatest: (following: boolean) => void
  startThinkingProgress: () => void
  tickThinkingProgress: () => void
  finishThinkingProgress: (messageId: string) => void
}

function elapsedSeconds(anchorAt: number): number {
  return Math.floor((Date.now() - anchorAt) / 1000)
}

export function createChatMessageListStore(): StoreApi<ChatMessageListState> {
  return createStore<ChatMessageListState>()((set) => ({
    isMessageSheetOpen: false,
    activeMessage: null,
    isFollowingLatest: true,
    thinkingAnchorAt: 0,
    thinkingSeconds: 0,
    thinkingDurations: {},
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
        thinkingSeconds: 0,
      })
    },
    tickThinkingProgress: () => {
      set((state) => ({
        thinkingSeconds: elapsedSeconds(state.thinkingAnchorAt),
      }))
    },
    finishThinkingProgress: (messageId) => {
      set((state) => {
        const seconds =
          state.thinkingAnchorAt > 0
            ? Math.max(CHAT_THINKING.minDoneSeconds, elapsedSeconds(state.thinkingAnchorAt))
            : 0
        return {
          thinkingAnchorAt: 0,
          thinkingSeconds: 0,
          thinkingDurations:
            seconds > 0
              ? { ...state.thinkingDurations, [messageId]: seconds }
              : state.thinkingDurations,
        }
      })
    },
  }))
}
