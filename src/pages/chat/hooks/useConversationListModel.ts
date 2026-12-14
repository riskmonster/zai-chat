import { useMemo } from 'react'

import { toConversationViews } from '../models/chat-view-model'
import type { ConversationListModel } from '../models/chat-view-model'
import { useChatStore } from '../store/chat.store'

export function useConversationListModel(): ConversationListModel {
  const conversations = useChatStore((state) => state.conversations)
  const conversationPhase = useChatStore((state) => state.conversationPhase)
  const conversationError = useChatStore((state) => state.conversationError)
  const conversationCursor = useChatStore((state) => state.conversationCursor)
  const conversationViews = useMemo(() => toConversationViews(conversations), [conversations])

  return {
    conversations: conversationViews,
    conversationPhase,
    conversationError: conversationError?.message ?? null,
    hasMoreConversations: conversationCursor !== undefined,
  }
}
