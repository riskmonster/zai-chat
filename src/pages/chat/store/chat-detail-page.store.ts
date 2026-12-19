import { createStore, type StoreApi } from 'zustand'

import type { ChatRecordAttachment, MediaAttachment } from '../models/chat-detail-page.model'

interface ChatDetailPageState {
  sessionConversationId: string | null
  chatRecord: ChatRecordAttachment | null
  mediaAttachments: readonly MediaAttachment[]
  /** 已确认的技能参数（表单提交累积），后续每轮发送自动合并 */
  confirmedParams: Record<string, unknown>
  setSessionConversationId: (conversationId: string) => void
  setChatRecord: (record: ChatRecordAttachment | null) => void
  setMediaAttachments: (
    update:
      | readonly MediaAttachment[]
      | ((current: readonly MediaAttachment[]) => readonly MediaAttachment[]),
  ) => void
  mergeConfirmedParams: (params: Record<string, unknown>) => void
}

export function createChatDetailPageStore(): StoreApi<ChatDetailPageState> {
  return createStore<ChatDetailPageState>()((set, get) => ({
    sessionConversationId: null,
    chatRecord: null,
    mediaAttachments: [],
    confirmedParams: {},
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
    mergeConfirmedParams: (params) => {
      set({ confirmedParams: { ...get().confirmedParams, ...params } })
    },
  }))
}
