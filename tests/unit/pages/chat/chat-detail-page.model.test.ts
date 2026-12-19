import { describe, expect, it } from 'vitest'

import type { ChatMessageView } from '@/pages/chat/models/chat-view-model'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'

import {
  CHAT_RECORD_MAX_CHARS,
  ChatMessageActionId,
  composeOutgoingText,
  isChatRunBusy,
  resolveChatMessageActions,
  resolveChatActivityLabel,
  toChatMessages,
  toChatRunState,
  type ChatRecordAttachment,
  type MediaAttachment,
} from '@/pages/chat/models/chat-detail-page.model'

function messageView(overrides: Partial<ChatMessageView>): ChatMessageView {
  return {
    id: 'm-1',
    role: 'assistant',
    text: '你好',
    render: { kind: 'markdown', text: '你好' },
    createdAt: new Date().toISOString(),
    timeLabel: '10:00',
    isStreaming: false,
    isThinking: false,
    stateLabel: null,
    isErrorState: false,
    ...overrides,
  }
}

describe('toChatMessages', () => {
  it('maps message fields and marks day separators only on day change', () => {
    const today = new Date()
    const yesterday = new Date(today.getTime() - 24 * 60 * 60 * 1000)
    const chatMessages = toChatMessages([
      messageView({ id: 'a', createdAt: yesterday.toISOString() }),
      messageView({ id: 'b', createdAt: yesterday.toISOString() }),
      messageView({ id: 'c', createdAt: today.toISOString() }),
    ])

    expect(chatMessages).toHaveLength(3)
    expect(chatMessages[0]?.dayLabel).toMatch(/月/)
    expect(chatMessages[1]?.dayLabel).toBeUndefined()
    expect(chatMessages[2]?.dayLabel).toBe('今天')
    expect(chatMessages[0]?.timeLabel).toBe('10:00')
  })

  it('returns empty array for empty input', () => {
    expect(toChatMessages([])).toEqual([])
  })

  it('attaches activity label only to thinking messages', () => {
    const chatMessages = toChatMessages(
      [
        messageView({ id: 't-1', isThinking: true, text: '' }),
        messageView({ id: 'n-1', isThinking: false }),
      ],
      '正在检索资料',
    )

    expect(chatMessages[0]?.activityLabel).toBe('正在检索资料')
    expect(chatMessages[1]?.activityLabel).toBeUndefined()
  })

  it('attaches render payload only to assistant messages', () => {
    const chatMessages = toChatMessages([
      messageView({ id: 'u-1', role: 'user', text: '问题' }),
      messageView({ id: 'a-1', role: 'assistant' }),
    ])

    expect(chatMessages[0]?.render).toBeUndefined()
    expect(chatMessages[1]?.render).toEqual({ kind: 'markdown', text: '你好' })
  })
})

describe('resolveChatActivityLabel', () => {
  it('prefers stopping, then tool activity, then default', () => {
    expect(resolveChatActivityLabel('stopping', true)).toBe('正在停止')
    expect(resolveChatActivityLabel('streaming', true)).toBe('正在检索资料')
    expect(resolveChatActivityLabel('queued', false)).toBeUndefined()
    expect(resolveChatActivityLabel('idle', false)).toBeUndefined()
  })
})

describe('toChatRunState', () => {
  it('maps run phases to chat run states', () => {
    expect(toChatRunState('idle')).toBe('idle')
    expect(toChatRunState('submitting')).toBe('submitting')
    expect(toChatRunState('queued')).toBe('running')
    expect(toChatRunState('streaming')).toBe('running')
    expect(toChatRunState('stopping')).toBe('stopping')
    expect(toChatRunState('completed')).toBe('idle')
    expect(toChatRunState('failed')).toBe('idle')
    expect(toChatRunState('cancelled')).toBe('idle')
  })
})

describe('isChatRunBusy', () => {
  it('is busy only for in-flight phases', () => {
    expect(isChatRunBusy('idle')).toBe(false)
    expect(isChatRunBusy('submitting')).toBe(true)
    expect(isChatRunBusy('queued')).toBe(true)
    expect(isChatRunBusy('streaming')).toBe(true)
    expect(isChatRunBusy('stopping')).toBe(true)
    expect(isChatRunBusy('completed')).toBe(false)
    expect(isChatRunBusy('failed')).toBe(false)
    expect(isChatRunBusy('cancelled')).toBe(false)
  })
})

describe('composeOutgoingText', () => {
  const record: ChatRecordAttachment = {
    id: 'chat-record-1',
    name: '聊天记录.txt',
    text: 'A: 你好\nB: 在吗',
  }

  it('returns trimmed text when no chat record is attached', () => {
    expect(composeOutgoingText('  你好  ', null)).toBe('你好')
    expect(composeOutgoingText('   ', null)).toBe('')
  })

  it('prefixes chat record content and appends user text', () => {
    expect(composeOutgoingText('帮我总结', record)).toBe(
      '【聊天记录：聊天记录.txt】\nA: 你好\nB: 在吗\n\n帮我总结',
    )
  })

  it('sends record alone when user text is empty', () => {
    expect(composeOutgoingText('  ', record)).toBe('【聊天记录：聊天记录.txt】\nA: 你好\nB: 在吗')
  })

  it('truncates oversized chat record content', () => {
    const longRecord: ChatRecordAttachment = {
      ...record,
      text: 'x'.repeat(CHAT_RECORD_MAX_CHARS + 100),
    }
    const content = composeOutgoingText('hi', longRecord)
    expect(content).toContain('x'.repeat(CHAT_RECORD_MAX_CHARS))
    expect(content).not.toContain('x'.repeat(CHAT_RECORD_MAX_CHARS + 1))
  })

  it('prefixes media markers before user text', () => {
    const media: MediaAttachment[] = [
      { id: 'm-1', label: '图片', kind: 'image', tempFilePath: '/tmp/a.jpg' },
      { id: 'm-2', label: '视频', kind: 'video', tempFilePath: '/tmp/b.mp4' },
    ]
    expect(composeOutgoingText('看看这个', null, media)).toBe('[图片] [视频]\n\n看看这个')
    expect(composeOutgoingText('', null, media)).toBe('[图片] [视频]')
  })

  it('combines chat record, media markers and text in order', () => {
    const media: MediaAttachment[] = [
      { id: 'm-1', label: '图片', kind: 'image', tempFilePath: '/tmp/a.jpg' },
    ]
    expect(composeOutgoingText('总结一下', record, media)).toBe(
      '【聊天记录：聊天记录.txt】\nA: 你好\nB: 在吗\n\n[图片]\n\n总结一下',
    )
  })
})

describe('resolveChatMessageActions', () => {
  const assistant: ChatMessage = {
    id: 'a-1',
    role: 'assistant',
    text: '回答',
  }

  it('offers copy/speak/share for assistant text and retry only for latest', () => {
    const actions = resolveChatMessageActions(assistant, {
      latestAssistantId: 'a-1',
      canRetry: true,
    })
    expect(actions.map((action) => action.id)).toEqual([
      ChatMessageActionId.COPY,
      ChatMessageActionId.SPEAK,
      ChatMessageActionId.SHARE,
      ChatMessageActionId.RETRY,
    ])
  })

  it('omits retry for non-latest or non-retryable messages', () => {
    const actions = resolveChatMessageActions(assistant, {
      latestAssistantId: 'other',
      canRetry: true,
    })
    expect(actions.map((action) => action.id)).not.toContain(ChatMessageActionId.RETRY)
  })

  it('offers only copy for user messages and nothing for thinking messages', () => {
    const userActions = resolveChatMessageActions(
      { id: 'u-1', role: 'user', text: '问题' },
      { latestAssistantId: null, canRetry: false },
    )
    expect(userActions.map((action) => action.id)).toEqual([ChatMessageActionId.COPY])

    const thinkingActions = resolveChatMessageActions(
      { id: 'a-2', role: 'assistant', text: '', isThinking: true },
      { latestAssistantId: 'a-2', canRetry: true },
    )
    expect(thinkingActions).toEqual([])
  })
})
