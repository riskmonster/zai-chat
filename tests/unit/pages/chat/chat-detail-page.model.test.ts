import { describe, expect, it } from 'vitest'

import type { ChatMessageView } from '@/pages/chat/models/chat-view-model'
import type { ChatPanelMessage } from '@/shared/ui/chat-panel/models/chat-panel.model'

import {
  CHAT_RECORD_MAX_CHARS,
  ChatMessageActionId,
  MOCK_VOICE_TRANSCRIPTS,
  composeOutgoingText,
  isChatRunBusy,
  pickMockVoiceTranscript,
  resolveChatMessageActions,
  resolvePanelActivityLabel,
  toChatPanelMessages,
  toChatPanelRunState,
  type ChatRecordAttachment,
  type PanelMediaAttachment,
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

describe('toChatPanelMessages', () => {
  it('maps message fields and marks day separators only on day change', () => {
    const today = new Date()
    const yesterday = new Date(today.getTime() - 24 * 60 * 60 * 1000)
    const panelMessages = toChatPanelMessages([
      messageView({ id: 'a', createdAt: yesterday.toISOString() }),
      messageView({ id: 'b', createdAt: yesterday.toISOString() }),
      messageView({ id: 'c', createdAt: today.toISOString() }),
    ])

    expect(panelMessages).toHaveLength(3)
    expect(panelMessages[0]?.dayLabel).toMatch(/月/)
    expect(panelMessages[1]?.dayLabel).toBeUndefined()
    expect(panelMessages[2]?.dayLabel).toBe('今天')
    expect(panelMessages[0]?.timeLabel).toBe('10:00')
  })

  it('returns empty array for empty input', () => {
    expect(toChatPanelMessages([])).toEqual([])
  })

  it('attaches activity label only to thinking messages', () => {
    const panelMessages = toChatPanelMessages(
      [
        messageView({ id: 't-1', isThinking: true, text: '' }),
        messageView({ id: 'n-1', isThinking: false }),
      ],
      '正在检索资料',
    )

    expect(panelMessages[0]?.activityLabel).toBe('正在检索资料')
    expect(panelMessages[1]?.activityLabel).toBeUndefined()
  })
})

describe('resolvePanelActivityLabel', () => {
  it('prefers stopping, then tool activity, then default', () => {
    expect(resolvePanelActivityLabel('stopping', true)).toBe('正在停止')
    expect(resolvePanelActivityLabel('streaming', true)).toBe('正在检索资料')
    expect(resolvePanelActivityLabel('queued', false)).toBeUndefined()
    expect(resolvePanelActivityLabel('idle', false)).toBeUndefined()
  })
})

describe('toChatPanelRunState', () => {
  it('maps run phases to panel run states', () => {
    expect(toChatPanelRunState('idle')).toBe('idle')
    expect(toChatPanelRunState('submitting')).toBe('submitting')
    expect(toChatPanelRunState('queued')).toBe('running')
    expect(toChatPanelRunState('streaming')).toBe('running')
    expect(toChatPanelRunState('stopping')).toBe('stopping')
    expect(toChatPanelRunState('completed')).toBe('idle')
    expect(toChatPanelRunState('failed')).toBe('idle')
    expect(toChatPanelRunState('cancelled')).toBe('idle')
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
    const media: PanelMediaAttachment[] = [
      { id: 'm-1', label: '图片', kind: 'image', tempFilePath: '/tmp/a.jpg' },
      { id: 'm-2', label: '视频', kind: 'video', tempFilePath: '/tmp/b.mp4' },
    ]
    expect(composeOutgoingText('看看这个', null, media)).toBe('[图片] [视频]\n\n看看这个')
    expect(composeOutgoingText('', null, media)).toBe('[图片] [视频]')
  })

  it('combines chat record, media markers and text in order', () => {
    const media: PanelMediaAttachment[] = [
      { id: 'm-1', label: '图片', kind: 'image', tempFilePath: '/tmp/a.jpg' },
    ]
    expect(composeOutgoingText('总结一下', record, media)).toBe(
      '【聊天记录：聊天记录.txt】\nA: 你好\nB: 在吗\n\n[图片]\n\n总结一下',
    )
  })
})

describe('pickMockVoiceTranscript', () => {
  it('returns a deterministic transcript from the mock list', () => {
    const first = pickMockVoiceTranscript(0)
    expect(MOCK_VOICE_TRANSCRIPTS).toContain(first)
    expect(pickMockVoiceTranscript(0)).toBe(first)
    expect(pickMockVoiceTranscript(MOCK_VOICE_TRANSCRIPTS.length)).toBe(first)
  })
})

describe('resolveChatMessageActions', () => {
  const assistant: ChatPanelMessage = {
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
