import { describe, expect, it } from 'vitest'

import type { ChatRunEvent } from '@/pages/chat/models/chat-events'
import type { Message, Run } from '@/pages/chat/models/chat-types'

import { chatDomainReducer } from '@/pages/chat/models/chat-reducer'
import { createInitialChatDomainState } from '@/pages/chat/models/chat-types'

const conversationId = '11111111-1111-4111-8111-111111111111'
const userId = '22222222-2222-4222-8222-222222222222'
const assistantId = '33333333-3333-4333-8333-333333333333'
const runId = '44444444-4444-4444-8444-444444444444'

describe('chatDomainReducer', () => {
  it('merges streamed deltas, ignores duplicate sequences, and completes the run', () => {
    const userMessage: Message = {
      id: userId,
      conversationId,
      role: 'user',
      content: { type: 'text', text: '你好' },
      status: 'pending',
      createdAt: '2026-11-07T10:00:00.000Z',
    }

    let state = chatDomainReducer(createInitialChatDomainState(), {
      type: 'send_accepted',
      conversationId,
      userMessage,
      assistantMessageId: assistantId,
      runId,
    })

    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: event({
        sequence: 1,
        type: 'delta',
        messageId: assistantId,
        data: { text: '你' },
      }),
    })
    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: event({
        sequence: 2,
        type: 'delta',
        messageId: assistantId,
        data: { text: '好' },
      }),
    })
    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: event({
        sequence: 2,
        type: 'delta',
        messageId: assistantId,
        data: { text: '重复' },
      }),
    })
    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: event({
        sequence: 3,
        type: 'done',
        messageId: assistantId,
        data: {
          status: 'completed',
          completedAt: '2026-11-07T10:00:02.000Z',
        },
      }),
    })

    const persisted = state.messagesByConversation[conversationId]?.[1]
    expect(persisted?.content.type === 'text' ? persisted.content.text : undefined).toBe('你好')
    expect(state.runsByConversation[conversationId]?.phase).toBe('completed')
  })

  it('marks a run as failed when an SSE error event arrives', () => {
    let state = chatDomainReducer(createInitialChatDomainState(), {
      type: 'run_snapshot',
      conversationId,
      run: runSnapshot('streaming'),
    })
    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: event({
        sequence: 1,
        type: 'error',
        messageId: assistantId,
        data: {
          code: 'MODEL_UNAVAILABLE',
          message: '模型暂时不可用',
          retryable: true,
        },
      }),
    })

    expect(state.runsByConversation[conversationId]?.phase).toBe('failed')
    expect(state.runsByConversation[conversationId]?.error).toMatchObject({
      code: 'MODEL_UNAVAILABLE',
      retryable: true,
    })
  })

  it('resets lastSequence when a snapshot carries a new run id', () => {
    const userMessage: Message = {
      id: userId,
      conversationId,
      role: 'user',
      content: { type: 'text', text: '你好' },
      status: 'pending',
      createdAt: '2026-11-07T10:00:00.000Z',
    }

    let state = chatDomainReducer(createInitialChatDomainState(), {
      type: 'send_accepted',
      conversationId,
      userMessage,
      assistantMessageId: assistantId,
      runId,
    })
    // 旧 run 已推进到 sequence 5
    for (let sequence = 1; sequence <= 5; sequence += 1) {
      state = chatDomainReducer(state, {
        type: 'run_event',
        conversationId,
        event: event({
          sequence,
          type: 'delta',
          messageId: assistantId,
          data: { text: 'x' },
        }),
      })
    }
    expect(state.runsByConversation[conversationId]?.lastSequence).toBe(5)

    // retry 返回新 run：快照必须重置游标，否则新 run 的 1..5 号事件会被丢弃
    const retriedRunId = '55555555-5555-4555-8555-555555555555'
    state = chatDomainReducer(state, {
      type: 'run_snapshot',
      conversationId,
      run: { ...runSnapshot('queued'), id: retriedRunId },
    })
    expect(state.runsByConversation[conversationId]?.lastSequence).toBe(-1)
    expect(state.runsByConversation[conversationId]?.runId).toBe(retriedRunId)

    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: {
        ...event({ sequence: 1, type: 'delta', messageId: assistantId, data: { text: '新' } }),
        runId: retriedRunId,
      },
    })
    expect(state.runsByConversation[conversationId]?.lastSequence).toBe(1)
  })

  it('ignores events that belong to a different run', () => {
    let state = chatDomainReducer(createInitialChatDomainState(), {
      type: 'run_snapshot',
      conversationId,
      run: runSnapshot('streaming'),
    })
    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: {
        ...event({
          sequence: 9,
          type: 'done',
          messageId: assistantId,
          data: { status: 'completed', completedAt: '2026-11-07T10:00:02.000Z' },
        }),
        runId: '66666666-6666-4666-8666-666666666666',
      },
    })
    expect(state.runsByConversation[conversationId]?.phase).toBe('streaming')
    expect(state.runsByConversation[conversationId]?.lastSequence).toBe(-1)
  })

  it('records tool activity and clears it once streaming starts', () => {
    const userMessage: Message = {
      id: userId,
      conversationId,
      role: 'user',
      content: { type: 'text', text: '查一下' },
      status: 'pending',
      createdAt: '2026-11-07T10:00:00.000Z',
    }

    let state = chatDomainReducer(createInitialChatDomainState(), {
      type: 'send_accepted',
      conversationId,
      userMessage,
      assistantMessageId: assistantId,
      runId,
    })

    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: event({
        sequence: 1,
        type: 'tool',
        data: { tool: 'web_search', status: 'started' },
      }),
    })
    expect(state.runsByConversation[conversationId]?.toolActivity).toMatchObject({
      tool: 'web_search',
      status: 'started',
    })

    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: event({
        sequence: 2,
        type: 'tool',
        data: { tool: 'web_search', status: 'succeeded' },
      }),
    })
    expect(state.runsByConversation[conversationId]?.toolActivity?.status).toBe('succeeded')

    state = chatDomainReducer(state, {
      type: 'run_event',
      conversationId,
      event: event({
        sequence: 3,
        type: 'delta',
        messageId: assistantId,
        data: { text: '结果' },
      }),
    })
    expect(state.runsByConversation[conversationId]?.toolActivity).toBeUndefined()
  })
})

type ChatRunEventInput = ChatRunEvent extends infer TEvent
  ? TEvent extends ChatRunEvent
    ? Omit<TEvent, 'runId'>
    : never
  : never

function event(input: ChatRunEventInput): ChatRunEvent {
  return {
    ...input,
    runId,
  }
}

function runSnapshot(status: Run['status']): Run {
  return {
    id: runId,
    conversationId,
    userMessageId: userId,
    assistantMessageId: assistantId,
    status,
    modelAlias: 'default',
    createdAt: '2026-11-07T10:00:00.000Z',
  }
}
