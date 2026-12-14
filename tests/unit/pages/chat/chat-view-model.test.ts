import { describe, expect, it } from 'vitest'

import type { Message } from '@/pages/chat/models/chat-types'
import { toChatMessageViews } from '@/pages/chat/models/chat-view-model'

const conversationId = '11111111-1111-4111-8111-111111111111'

function message(overrides: Partial<Message>): Message {
  return {
    id: 'm-1',
    conversationId,
    role: 'assistant',
    content: { type: 'text', text: '' },
    status: 'completed',
    createdAt: '2026-11-07T10:00:00.000Z',
    ...overrides,
  }
}

describe('toChatMessageViews thinking semantics', () => {
  it('marks pending and textless streaming assistant messages as thinking', () => {
    const views = toChatMessageViews([
      message({ id: 'p-1', status: 'pending' }),
      message({ id: 's-1', status: 'streaming', content: { type: 'text', text: '' } }),
      message({ id: 's-2', status: 'streaming', content: { type: 'text', text: '你好' } }),
      message({
        id: 'u-1',
        role: 'user',
        status: 'pending',
        content: { type: 'text', text: '问' },
      }),
    ])

    expect(views[0]?.isThinking).toBe(true)
    expect(views[1]?.isThinking).toBe(true)
    expect(views[2]?.isThinking).toBe(false)
    expect(views[2]?.isStreaming).toBe(true)
    expect(views[3]?.isThinking).toBe(false)
  })

  it('maps failed errorCode to a friendly state label', () => {
    const views = toChatMessageViews([
      message({ status: 'failed', errorCode: 'MODEL_RATE_LIMITED' }),
      message({ id: 'm-2', status: 'failed' }),
      message({ id: 'm-3', status: 'cancelled' }),
    ])

    expect(views[0]?.stateLabel).toBe('模型请求频率受限，请稍后重试')
    expect(views[1]?.stateLabel).toBe('生成失败，请稍后重试')
    expect(views[2]?.stateLabel).toBe('已停止')
  })
})
