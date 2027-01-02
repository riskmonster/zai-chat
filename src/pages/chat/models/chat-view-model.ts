import { formatConversationTime } from '@/shared/lib/datetime'
import type { ChatRender } from '@/shared/ui/chat/models/chat-content.model'

import type { Conversation, Message } from './chat-types'
import { messageContentToText, toMessageRender } from './chat-types'
import { describeRunErrorCode } from './chat-error-messages'
import { validateMessageContent } from './chat-render-validator'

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
  render: ChatRender
  createdAt: string
  timeLabel: string
  isStreaming: boolean
  isThinking: boolean
  stateLabel: string | null
  isErrorState: boolean
  /** 答后追问建议 chips；仅 assistant 消息且后端下发时存在 */
  suggestions?: readonly string[]
}

export interface ConversationListModel {
  conversations: ConversationView[]
  conversationPhase: 'idle' | 'loading' | 'ready' | 'empty' | 'error'
  conversationError: string | null
  /** 是否存在下一页游标（由后端 nextCursor 决定） */
  hasMoreConversations: boolean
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
  /** 最近一次工具调用仍在执行（SSE tool.started 未结束） */
  isRunToolActive: boolean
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
    const content = role === 'assistant' ? validateMessageContent(message.content) : message.content
    const text = messageContentToText(content)
    // pending 覆盖 queued/submitting 等待期；streaming 仅在尚无文本时算思考，
    // 有增量文本后进入正常渲染 + 光标，保证 SSE 流式预览即时可见。
    const isThinking =
      role === 'assistant' &&
      (message.status === 'pending' || (message.status === 'streaming' && text.length === 0))

    let stateLabel: string | null = null
    if (message.status === 'cancelled') {
      stateLabel = '已停止'
    } else if (message.status === 'failed') {
      stateLabel = describeRunErrorCode(message.errorCode)
    }

    const render = toMessageRender(content)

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
      ...(message.suggestions !== undefined ? { suggestions: message.suggestions } : {}),
    }
  })
}
