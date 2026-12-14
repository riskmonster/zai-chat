import { useMemo } from 'react'

import { selectMessageError, selectMessages, selectRun } from '../models/chat-selectors'
import { toChatMessageViews } from '../models/chat-view-model'
import type { ChatDetailModel } from '../models/chat-view-model'
import { useChatStore } from '../store/chat.store'

export function useChatDetailModel(routeConversationId: string | null): ChatDetailModel {
  const conversationId = routeConversationId
  const rawMessages = useChatStore((state) => selectMessages(state, conversationId))
  const run = useChatStore((state) => selectRun(state, conversationId))
  const messagePhase = useChatStore((state) =>
    conversationId === null ? 'idle' : (state.messagePhaseByConversation[conversationId] ?? 'idle'),
  )
  const messageError = useChatStore((state) => selectMessageError(state, conversationId))
  const messages = useMemo(() => toChatMessageViews(rawMessages), [rawMessages])
  const runPhase = run?.phase ?? 'idle'

  return {
    conversationId,
    messages,
    runPhase,
    messagePhase,
    runError: run?.error?.message ?? null,
    messageError: messageError?.message ?? null,
    canRetry: runPhase === 'completed' || runPhase === 'failed' || runPhase === 'cancelled',
    shouldShowRunRetry: runPhase === 'failed' || runPhase === 'cancelled',
    isRunToolActive: run?.toolActivity?.status === 'started',
  }
}
