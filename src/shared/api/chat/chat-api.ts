import {
  conversationsConversationIdMessagesUsingGet,
  conversationsConversationIdMessagesUsingPost,
  conversationsConversationIdUsingDelete,
  conversationsConversationIdUsingGet,
  conversationsConversationIdUsingPut,
  conversationsUsingGet,
  conversationsUsingPost,
  runsRunIdCancelUsingPost,
  runsRunIdRetryUsingPost,
  runsRunIdUsingGet,
} from '@/generated/openapi'

/**
 * 会话/消息/run 传输层：只封装 OpenAPI 端点调用，返回生成 DTO，不做领域映射。
 * 领域类型（Conversation/MessagePage/Run 等）与映射由 pages/chat 的 service 负责。
 */
export const chatApi = {
  listConversations(
    input: { cursor?: string; limit?: number } = {},
  ): ReturnType<typeof conversationsUsingGet> {
    const { cursor, limit = 20 } = input
    return conversationsUsingGet({
      params: {
        limit,
        ...(cursor !== undefined ? { cursor } : {}),
      },
    })
  },
  createConversation(title?: string): ReturnType<typeof conversationsUsingPost> {
    return conversationsUsingPost({
      body: title !== undefined && title.length > 0 ? { title } : {},
    })
  },
  getConversation(conversationId: string): ReturnType<typeof conversationsConversationIdUsingGet> {
    return conversationsConversationIdUsingGet({
      params: { conversationId },
    })
  },
  listMessages(input: {
    conversationId: string
    cursor?: string
    limit?: number
  }): ReturnType<typeof conversationsConversationIdMessagesUsingGet> {
    const { conversationId, cursor, limit = 20 } = input
    return conversationsConversationIdMessagesUsingGet({
      params: {
        conversationId,
        limit,
        ...(cursor !== undefined ? { cursor } : {}),
      },
    })
  },
  sendMessage(input: {
    conversationId: string
    clientMessageId: string
    text: string
    skillId?: string | null | undefined
    subSkillId?: string | null | undefined
    params?: Record<string, unknown> | undefined
    attachmentIds?: string[] | undefined
  }): ReturnType<typeof conversationsConversationIdMessagesUsingPost> {
    const { conversationId, clientMessageId, text, skillId, subSkillId, params, attachmentIds } =
      input
    return conversationsConversationIdMessagesUsingPost({
      params: { conversationId },
      body: {
        clientMessageId,
        content: {
          type: 'text',
          text,
        },
        stream: true,
        ...(skillId !== undefined && skillId !== null ? { skillId } : {}),
        ...(subSkillId !== undefined && subSkillId !== null ? { subSkillId } : {}),
        ...(params !== undefined ? { params } : {}),
        ...(attachmentIds !== undefined && attachmentIds.length > 0 ? { attachmentIds } : {}),
      },
    })
  },
  renameConversation(input: {
    conversationId: string
    title: string
  }): ReturnType<typeof conversationsConversationIdUsingPut> {
    return conversationsConversationIdUsingPut({
      params: { conversationId: input.conversationId },
      body: { title: input.title },
    })
  },
  deleteConversation(
    conversationId: string,
  ): ReturnType<typeof conversationsConversationIdUsingDelete> {
    return conversationsConversationIdUsingDelete({
      params: { conversationId },
    })
  },
  getRun(runId: string): ReturnType<typeof runsRunIdUsingGet> {
    return runsRunIdUsingGet({
      params: { runId },
    })
  },
  cancelRun(runId: string): ReturnType<typeof runsRunIdCancelUsingPost> {
    return runsRunIdCancelUsingPost({
      params: { runId },
    })
  },
  retryRun(runId: string): ReturnType<typeof runsRunIdRetryUsingPost> {
    return runsRunIdRetryUsingPost({
      params: { runId },
      body: {},
    })
  },
}
