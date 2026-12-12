import { describe, expect, it } from 'vitest'

import { createChatPanelStore } from '@/shared/ui/chat-panel/chat-panel.store'

describe('chatPanelStore', () => {
  it('initializes draft from the constructor argument', () => {
    const store = createChatPanelStore('初始草稿')

    expect(store.getState().draft).toBe('初始草稿')
    expect(store.getState().isFollowingLatest).toBe(true)
    expect(store.getState().composerMode).toBe('text')
  })

  it('toggles submit guard flags together', () => {
    const store = createChatPanelStore('')

    store.getState().startSubmit()
    expect(store.getState().isWaitingForSubmit).toBe(true)
    expect(store.getState().isSubmittingRequest).toBe(true)

    store.getState().finishSubmit()
    expect(store.getState().isWaitingForSubmit).toBe(false)
    expect(store.getState().isSubmittingRequest).toBe(false)
  })

  it('tool panel toggle always closes the tool sheet', () => {
    const store = createChatPanelStore('')

    store.getState().openToolSheet()
    expect(store.getState().isToolSheetOpen).toBe(true)

    store.getState().toggleToolPanel()
    expect(store.getState().isToolPanelOpen).toBe(true)
    expect(store.getState().isToolSheetOpen).toBe(false)

    store.getState().toggleToolPanel()
    expect(store.getState().isToolPanelOpen).toBe(false)
  })

  it('message sheet keeps the active message until closed', () => {
    const store = createChatPanelStore('')
    const message = { id: 'm-1', role: 'user' as const, text: 'hi' }

    store.getState().openMessageSheet(message)
    expect(store.getState().isMessageSheetOpen).toBe(true)
    expect(store.getState().activeMessage).toEqual(message)

    store.getState().closeMessageSheet()
    expect(store.getState().isMessageSheetOpen).toBe(false)
    expect(store.getState().activeMessage).toEqual(message)
  })

  it('resetVoice clears recording state only', () => {
    const store = createChatPanelStore('draft')

    store.getState().startVoiceRecording()
    store.getState().setVoiceCancelHint(true)
    store.getState().setVoiceElapsedSeconds(12)
    store.getState().resetVoice()

    expect(store.getState().isVoiceRecording).toBe(false)
    expect(store.getState().isVoiceCancelHint).toBe(false)
    expect(store.getState().voiceElapsedSeconds).toBe(0)
    expect(store.getState().draft).toBe('draft')
  })
})
