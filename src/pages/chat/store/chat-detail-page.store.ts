import { createStore, type StoreApi } from 'zustand'

import type { ChatRecordAttachment, PanelMediaAttachment } from '../models/chat-detail-page.model'

interface ChatDetailPageState {
  sessionConversationId: string | null
  chatRecord: ChatRecordAttachment | null
  mediaAttachments: readonly PanelMediaAttachment[]
  setSessionConversationId: (conversationId: string) => void
  setChatRecord: (record: ChatRecordAttachment | null) => void
  setMediaAttachments: (
    update:
      | readonly PanelMediaAttachment[]
      | ((current: readonly PanelMediaAttachment[]) => readonly PanelMediaAttachment[]),
  ) => void
}

export function createChatDetailPageStore(): StoreApi<ChatDetailPageState> {
  return createStore<ChatDetailPageState>()((set, get) => ({
    sessionConversationId: null,
    chatRecord: null,
    mediaAttachments: [],
    setSessionConversationId: (sessionConversationId) => {
      set({ sessionConversationId })
    },
    setChatRecord: (chatRecord) => {
      set({ chatRecord })
    },
    setMediaAttachments: (update) => {
      const next = typeof update === 'function' ? update(get().mediaAttachments) : update
      set({ mediaAttachments: next })
    },
  }))
}
