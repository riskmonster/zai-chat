import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { StreamRunEventsOptions } from '@/pages/chat/services/chat-stream.service'
import type { ChatService } from '@/pages/chat/services/chat.service'
import { createChatController } from '@/pages/chat/hooks/useChatController'
import {
  createInitialChatDomainState,
  type Conversation,
  type Message,
  type Run,
} from '@/pages/chat/models/chat-types'
import { useChatStore } from '@/pages/chat/store/chat.store'

const { apiMock } = vi.hoisted(() => ({
  apiMock: {
    listConversations: vi.fn(),
    createConversation: vi.fn(),
    listMessages: vi.fn(),
    sendMessage: vi.fn(),
    getRun: vi.fn(),
    cancelRun: vi.fn(),
    retryRun: vi.fn(),
    streamRun: vi.fn(),
  },
}))

vi.mock('@/pages/chat/services/chat.service', () => ({
  chatService: apiMock,
}))

vi.mock('@tarojs/taro', () => ({
  default: {
    showToast: vi.fn(),
  },
}))

const conversation: Conversation = {
  id: 'conversation-1',
  title: '你好',
  createdAt: '2026-11-07T10:00:00.000Z',
  updatedAt: '2026-11-07T10:00:00.000Z',
}

const userMessage: Message = {
  id: 'user-1',
  conversationId: conversation.id,
  role: 'user',
  content: { type: 'text', text: '你好' },
  status: 'pending',
  createdAt: '2026-11-07T10:00:00.000Z',
}

const assistantMessageId = 'assistant-1'
const runId = 'run-1'

describe('chatController', () => {
  beforeEach(() => {
    useChatStore.setState({
      ...createInitialChatDomainState(),
      applyDomainAction: useChatStore.getState().applyDomainAction,
    })
    vi.clearAllMocks()
  })

  it('creates a conversation, sends a message, and applies streamed events', async () => {
    let streamOptions: StreamRunEventsOptions | undefined
    const connection = { abort: vi.fn() }
    apiMock.createConversation.mockResolvedValue(conversation)
    apiMock.sendMessage.mockResolvedValue({
      userMessage,
      assistantMessageId,
      runId,
    })
    apiMock.streamRun.mockImplementation((options: StreamRunEventsOptions) => {
      streamOptions = options
      return connection
    })

    const controller = createChatController({
      api: apiMock as unknown as ChatService,
      createMessageId: () => userMessage.id,
      now: () => userMessage.createdAt,
    })
    const result = await controller.sendText(null, '  你好  ')

    expect(result).toEqual({ accepted: true, conversationId: conversation.id })
    expect(useChatStore.getState().activeConversationId).toBe(conversation.id)
    expect(useChatStore.getState().runsByConversation[conversation.id]?.phase).toBe('queued')

    streamOptions?.onEvent({
      sequence: 1,
      type: 'delta',
      runId,
      messageId: assistantMessageId,
      data: { text: '你好，' },
    })
    streamOptions?.onEvent({
      sequence: 2,
      type: 'delta',
      runId,
      messageId: assistantMessageId,
      data: { text: '很高兴见到你。' },
    })
    streamOptions?.onEvent({
      sequence: 3,
      type: 'done',
      runId,
      messageId: assistantMessageId,
      data: {
        status: 'completed',
        completedAt: '2026-11-07T10:00:02.000Z',
      },
    })

    const persisted = useChatStore.getState().messagesByConversation[conversation.id]?.[1]
    expect(persisted?.content.type === 'text' ? persisted.content.text : undefined).toBe(
      '你好，很高兴见到你。',
    )
    expect(useChatStore.getState().runsByConversation[conversation.id]?.phase).toBe('completed')
    expect(connection.abort).toHaveBeenCalled()
  })

  it('loads the next conversation page and merges it into the list', async () => {
    const olderConversation: Conversation = {
      ...conversation,
      id: 'conversation-2',
      title: '更早的会话',
      updatedAt: '2026-11-07T09:00:00.000Z',
    }
    useChatStore.setState({
      conversations: [conversation],
      conversationCursor: 'cursor-1',
      conversationPhase: 'ready',
    })
    apiMock.listConversations.mockResolvedValue({
      items: [olderConversation],
      nextCursor: 'cursor-2',
    })

    const controller = createChatController({ api: apiMock as unknown as ChatService })
    const didLoad = await controller.loadMoreConversations()

    expect(didLoad).toBe(true)
    expect(apiMock.listConversations).toHaveBeenCalledWith({ cursor: 'cursor-1' })
    expect(useChatStore.getState().conversationCursor).toBe('cursor-2')
    expect(useChatStore.getState().conversations.map((item) => item.id)).toEqual([
      'conversation-1',
      'conversation-2',
    ])
  })

  it('skips load-more without a cursor and reports request failure', async () => {
    const controller = createChatController({ api: apiMock as unknown as ChatService })

    await expect(controller.loadMoreConversations()).resolves.toBe(false)
    expect(apiMock.listConversations).not.toHaveBeenCalled()

    useChatStore.setState({
      conversations: [conversation],
      conversationCursor: 'cursor-1',
      conversationPhase: 'ready',
    })
    apiMock.listConversations.mockRejectedValue(new Error('网络错误'))

    await expect(controller.loadMoreConversations()).resolves.toBe(false)
    expect(useChatStore.getState().conversationCursor).toBe('cursor-1')
  })

  it('keeps the composer eligible for retry when sending fails', async () => {
    apiMock.createConversation.mockResolvedValue(conversation)
    apiMock.sendMessage.mockRejectedValue(new Error('网络错误'))

    const controller = createChatController({
      api: apiMock as unknown as ChatService,
      createMessageId: () => userMessage.id,
      now: () => userMessage.createdAt,
    })
    const result = await controller.sendText(conversation.id, '你好')

    expect(result).toEqual({ accepted: false, conversationId: conversation.id })
    expect(useChatStore.getState().messagesByConversation[conversation.id]).toEqual([])
    expect(useChatStore.getState().runsByConversation[conversation.id]?.phase).toBe('failed')
  })

  it('cancels the active run and reconciles the authoritative state', async () => {
    const cancelledRun: Run = {
      id: runId,
      conversationId: conversation.id,
      userMessageId: userMessage.id,
      assistantMessageId,
      status: 'cancelled',
      modelAlias: 'default',
      createdAt: '2026-11-07T10:00:00.000Z',
      completedAt: '2026-11-07T10:00:03.000Z',
    }
    useChatStore.setState({
      runsByConversation: {
        [conversation.id]: {
          phase: 'streaming',
          runId,
          userMessageId: userMessage.id,
          assistantMessageId,
          lastSequence: 2,
          error: null,
        },
      },
    })
    apiMock.cancelRun.mockResolvedValue(cancelledRun)

    const controller = createChatController({ api: apiMock as unknown as ChatService })
    await controller.stopGeneration(conversation.id)

    expect(apiMock.cancelRun).toHaveBeenCalledWith(runId)
    expect(useChatStore.getState().runsByConversation[conversation.id]?.phase).toBe('cancelled')
  })

  it('sends a message through the generation run flow', async () => {
    const persistedMessage: Message = {
      ...userMessage,
      id: 'message-server-1',
      status: 'completed',
      completedAt: userMessage.createdAt,
    }
    const connection = { abort: vi.fn() }
    apiMock.sendMessage.mockResolvedValue({
      userMessage: persistedMessage,
      assistantMessageId,
      runId,
    })
    apiMock.streamRun.mockReturnValue(connection)

    const controller = createChatController({
      api: apiMock as unknown as ChatService,
      createMessageId: () => userMessage.id,
      now: () => userMessage.createdAt,
    })
    const result = await controller.sendText(conversation.id, '你好')

    expect(result.accepted).toBe(true)
    expect(apiMock.sendMessage).toHaveBeenCalledWith({
      conversationId: conversation.id,
      clientMessageId: userMessage.id,
      text: '你好',
      subSkillId: null,
    })
    const messages = useChatStore.getState().messagesByConversation[conversation.id]
    expect(messages?.[0]).toEqual(persistedMessage)
    expect(messages?.[1]).toMatchObject({
      id: assistantMessageId,
      conversationId: conversation.id,
      role: 'assistant',
      status: 'pending',
      content: { type: 'text', text: '' },
    })
    expect(useChatStore.getState().runsByConversation[conversation.id]).toMatchObject({
      phase: 'queued',
      runId,
      assistantMessageId,
    })
    expect(apiMock.streamRun).toHaveBeenCalledWith(expect.objectContaining({ runId }))
  })
})
