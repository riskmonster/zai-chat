import { createStore, type StoreApi } from 'zustand'

interface ChatDetailPageState {
  sessionConversationId: string | null
  /** 发送请求在途（含新会话懒创建窗口）：用于补充合成思考消息 */
  isAwaitingReply: boolean
  /** 已确认的技能参数（表单提交累积），后续每轮发送自动合并 */
  confirmedParams: Record<string, unknown>
  setSessionConversationId: (conversationId: string) => void
  setAwaitingReply: (awaiting: boolean) => void
  mergeConfirmedParams: (params: Record<string, unknown>) => void
}

export function createChatDetailPageStore(): StoreApi<ChatDetailPageState> {
  return createStore<ChatDetailPageState>()((set, get) => ({
    sessionConversationId: null,
    isAwaitingReply: false,
    confirmedParams: {},
    setSessionConversationId: (sessionConversationId) => {
      set({ sessionConversationId })
    },
    setAwaitingReply: (isAwaitingReply) => {
      set({ isAwaitingReply })
    },
    mergeConfirmedParams: (params) => {
      set({ confirmedParams: { ...get().confirmedParams, ...params } })
    },
  }))
}
