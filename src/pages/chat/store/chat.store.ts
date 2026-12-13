import { create, type StoreApi } from 'zustand'

import type { ChatDomainAction } from '../models/chat-reducer'
import { chatDomainReducer } from '../models/chat-reducer'
import { createInitialChatDomainState, type ChatDomainState } from '../models/chat-types'

export interface ChatStoreState extends ChatDomainState {
  applyDomainAction: (action: ChatDomainAction) => void
}

/**
 * 聊天领域模块单例：会话列表页与详情页共享同一份领域状态，
 * 且承载活跃 SSE 连接生命周期，页面卸载不得回收，故使用 create() 而非实例级 store。
 */
export const useChatStore = create<ChatStoreState>()((set) => ({
  ...createInitialChatDomainState(),
  applyDomainAction: (action) => {
    set((state) => chatDomainReducer(state, action))
  },
}))

export type ChatStoreApi = StoreApi<ChatStoreState>
