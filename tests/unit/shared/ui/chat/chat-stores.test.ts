import { describe, expect, it } from 'vitest'

import { createChatComposerStore } from '@/shared/ui/chat/stores/chat-composer.store'
import {
  CHAT_THINKING,
  resolveChatMessageLayoutMode,
  thinkingPercentForElapsed,
} from '@/shared/ui/chat/models/chat-message.model'
import { createChatMessageListStore } from '@/shared/ui/chat/stores/chat-message-list.store'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'

describe('createChatComposerStore', () => {
  it('initializes draft and toggles submit/composer state', () => {
    const store = createChatComposerStore('草稿')
    expect(store.getState().draft).toBe('草稿')
    expect(store.getState().composerMode).toBe('text')

    store.getState().setDraft('新草稿')
    store.getState().startSubmit()
    expect(store.getState().isWaitingForSubmit).toBe(true)
    expect(store.getState().isSubmittingRequest).toBe(true)

    store.getState().finishSubmit()
    expect(store.getState().isSubmittingRequest).toBe(false)

    store.getState().toggleComposerMode()
    expect(store.getState().composerMode).toBe('voice')
    store.getState().toggleComposerMode()
    expect(store.getState().composerMode).toBe('text')
  })

  it('manages voice recording flags', () => {
    const store = createChatComposerStore('')
    store.getState().startVoiceRecording()
    expect(store.getState().isVoiceRecording).toBe(true)
    store.getState().setVoiceCancelHint(true)
    store.getState().setVoiceElapsedSeconds(3)
    expect(store.getState().isVoiceCancelHint).toBe(true)
    expect(store.getState().voiceElapsedSeconds).toBe(3)
    store.getState().resetVoice()
    expect(store.getState().isVoiceRecording).toBe(false)
    expect(store.getState().voiceElapsedSeconds).toBe(0)
  })
})

describe('createChatMessageListStore', () => {
  it('tracks sheet state and follow-latest flag', () => {
    const store = createChatMessageListStore()
    expect(store.getState().isFollowingLatest).toBe(true)

    const message: ChatMessage = { id: 'm-1', role: 'user', text: '你好' }
    store.getState().openMessageSheet(message)
    expect(store.getState().isMessageSheetOpen).toBe(true)
    expect(store.getState().activeMessage?.id).toBe('m-1')

    store.getState().closeMessageSheet()
    expect(store.getState().isMessageSheetOpen).toBe(false)

    store.getState().setFollowingLatest(false)
    expect(store.getState().isFollowingLatest).toBe(false)
  })

  it('advances thinking progress within bounds', () => {
    const store = createChatMessageListStore()
    store.getState().startThinkingProgress()
    store.getState().tickThinkingProgress()
    const percent = store.getState().thinkingPercent
    expect(percent).toBeGreaterThanOrEqual(CHAT_THINKING.initialPercent)
    expect(percent).toBeLessThanOrEqual(CHAT_THINKING.maxPercent)
  })
})

describe('thinkingPercentForElapsed', () => {
  it('starts at initial, grows with elapsed, caps at max', () => {
    expect(thinkingPercentForElapsed(0)).toBe(CHAT_THINKING.initialPercent)
    expect(thinkingPercentForElapsed(-100)).toBe(CHAT_THINKING.initialPercent)
    const mid = thinkingPercentForElapsed(10_000)
    expect(mid).toBeGreaterThan(CHAT_THINKING.initialPercent)
    expect(mid).toBeLessThan(CHAT_THINKING.maxPercent)
    expect(thinkingPercentForElapsed(10 * 60 * 1000)).toBe(CHAT_THINKING.maxPercent)
  })
})

describe('resolveChatMessageLayoutMode', () => {
  it('renders structured assistant messages as full-width documents', () => {
    expect(
      resolveChatMessageLayoutMode({
        role: 'assistant',
        render: { kind: 'markdown', text: '## 标题' },
      }),
    ).toBe('document')
  })

  it('keeps user and plain assistant text in bubbles', () => {
    expect(resolveChatMessageLayoutMode({ role: 'user' })).toBe('bubble')
    expect(resolveChatMessageLayoutMode({ role: 'assistant' })).toBe('bubble')
  })
})
