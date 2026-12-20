import { chatApi as transport } from '@/shared/api/chat'

import type {
  Conversation,
  ConversationPage,
  MessagePage,
  Run,
  SendMessageAccepted,
} from '../models/chat-types'
import {
  toConversation,
  toConversationPage,
  toMessagePage,
  toRun,
  toSendMessageAccepted,
} from './chat-mapper'
import {
  streamRunEvents,
  type StreamConnection,
  type StreamRunEventsOptions,
} from './chat-stream.service'

interface SendMessageInput {
  conversationId: string
  clientMessageId: string
  text: string
  skillId?: string | null | undefined
  subSkillId?: string | null | undefined
  params?: Record<string, unknown> | undefined
  attachmentIds?: string[] | undefined
}

interface StreamRunInput extends Omit<StreamRunEventsOptions, 'runId'> {
  runId: string
}

export interface ChatService {
  listConversations(input?: { cursor?: string; limit?: number }): Promise<ConversationPage>
  createConversation(title?: string): Promise<Conversation>
  getConversation(conversationId: string): Promise<Conversation>
  listMessages(input: {
    conversationId: string
    cursor?: string
    limit?: number
  }): Promise<MessagePage>
  sendMessage(input: SendMessageInput): Promise<SendMessageAccepted>
  renameConversation(input: { conversationId: string; title: string }): Promise<Conversation>
  deleteConversation(conversationId: string): Promise<void>
  getRun(runId: string): Promise<Run>
  cancelRun(runId: string): Promise<Run>
  retryRun(runId: string): Promise<Run>
  streamRun(input: StreamRunInput): StreamConnection
}

/**
 * 会话领域薄路由层：只做 transport 调用与 DTO→领域映射，不感知 store 与 UI。
 */
export const chatService: ChatService = {
  async listConversations(input) {
    return toConversationPage(await transport.listConversations(input))
  },
  async createConversation(title) {
    return toConversation(await transport.createConversation(title))
  },
  async getConversation(conversationId) {
    return toConversation(await transport.getConversation(conversationId))
  },
  async listMessages(input) {
    return toMessagePage(await transport.listMessages(input))
  },
  async sendMessage(input) {
    return toSendMessageAccepted(await transport.sendMessage(input))
  },
  async renameConversation(input) {
    return toConversation(await transport.renameConversation(input))
  },
  async deleteConversation(conversationId) {
    await transport.deleteConversation(conversationId)
  },
  async getRun(runId) {
    return toRun(await transport.getRun(runId))
  },
  async cancelRun(runId) {
    return toRun(await transport.cancelRun(runId))
  },
  async retryRun(runId) {
    return toRun(await transport.retryRun(runId))
  },
  streamRun(input) {
    return streamRunEvents(input)
  },
}
