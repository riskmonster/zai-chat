import { formatConversationTime } from '@/shared/lib/datetime'

import type { Conversation, Message, MessageRender } from './chat-types'
import { messageContentToText, toMessageRender } from './chat-types'

export interface ConversationView {
  id: string
  title: string
  preview: string
  timeLabel: string
}

export interface ChatMessageView {
  id: string
  role: 'user' | 'assistant'
  text: string
  render: MessageRender
  createdAt: string
  timeLabel: string
  isStreaming: boolean
  isThinking: boolean
  stateLabel: string | null
  isErrorState: boolean
}

export interface ConversationListModel {
  conversations: ConversationView[]
  conversationPhase: 'idle' | 'loading' | 'ready' | 'empty' | 'error'
  conversationError: string | null
}

export interface ChatDetailModel {
  conversationId: string | null
  messages: ChatMessageView[]
  runPhase:
    | 'idle'
    | 'submitting'
    | 'queued'
    | 'streaming'
    | 'stopping'
    | 'completed'
    | 'failed'
    | 'cancelled'
  messagePhase: 'idle' | 'loading' | 'ready' | 'empty' | 'error'
  runError: string | null
  messageError: string | null
  canRetry: boolean
  shouldShowRunRetry: boolean
}

export function toConversationViews(conversations: Conversation[]): ConversationView[] {
  return conversations.map((conversation) => ({
    id: conversation.id,
    title: conversation.title,
    preview: conversation.lastMessagePreview ?? '继续这次对话',
    timeLabel: formatConversationTime(conversation.lastMessageAt ?? conversation.updatedAt),
  }))
}

export function toChatMessageViews(messages: Message[]): ChatMessageView[] {
  return messages.map((message) => {
    const role = message.role === 'user' ? 'user' : 'assistant'
    const text = messageContentToText(message.content)
    const isThinking =
      role === 'assistant' && (message.status === 'pending' || message.status === 'streaming')

    let stateLabel: string | null = null
    if (message.status === 'cancelled') {
      stateLabel = '已停止'
    } else if (message.status === 'failed') {
      stateLabel = '生成失败'
    }

    const render = toMessageRender(message.content)

    return {
      id: message.id,
      role,
      text,
      render,
      createdAt: message.createdAt,
      timeLabel: formatConversationTime(message.createdAt),
      isStreaming: role === 'assistant' && message.status === 'streaming',
      isThinking,
      stateLabel,
      isErrorState: message.status === 'failed',
    }
  })
}
