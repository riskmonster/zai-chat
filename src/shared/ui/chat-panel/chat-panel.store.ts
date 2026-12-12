import { createStore, type StoreApi } from 'zustand'

import type { ChatPanelComposerMode, ChatPanelMessage } from './models/chat-panel.model'

interface ChatPanelState {
  draft: string
  isWaitingForSubmit: boolean
  isSubmittingRequest: boolean
  isToolSheetOpen: boolean
  isToolPanelOpen: boolean
  isMessageSheetOpen: boolean
  activeMessage: ChatPanelMessage | null
  isFollowingLatest: boolean
  composerMode: ChatPanelComposerMode
  isVoiceRecording: boolean
  isVoiceCancelHint: boolean
  voiceElapsedSeconds: number
  setDraft: (draft: string) => void
  startSubmit: () => void
  finishSubmit: () => void
  openToolSheet: () => void
  closeToolSheet: () => void
  toggleToolPanel: () => void
  closeToolPanel: () => void
  openMessageSheet: (message: ChatPanelMessage) => void
  closeMessageSheet: () => void
  setFollowingLatest: (following: boolean) => void
  toggleComposerMode: () => void
  startVoiceRecording: () => void
  setVoiceCancelHint: (hint: boolean) => void
  setVoiceElapsedSeconds: (seconds: number) => void
  resetVoice: () => void
}

export function createChatPanelStore(initialDraft: string): StoreApi<ChatPanelState> {
  return createStore<ChatPanelState>()((set) => ({
    draft: initialDraft,
    isWaitingForSubmit: false,
    isSubmittingRequest: false,
    isToolSheetOpen: false,
    isToolPanelOpen: false,
    isMessageSheetOpen: false,
    activeMessage: null,
    isFollowingLatest: true,
    composerMode: 'text',
    isVoiceRecording: false,
    isVoiceCancelHint: false,
    voiceElapsedSeconds: 0,
    setDraft: (draft) => {
      set({ draft })
    },
    startSubmit: () => {
      set({ isWaitingForSubmit: true, isSubmittingRequest: true })
    },
    finishSubmit: () => {
      set({ isWaitingForSubmit: false, isSubmittingRequest: false })
    },
    openToolSheet: () => {
      set({ isToolSheetOpen: true })
    },
    closeToolSheet: () => {
      set({ isToolSheetOpen: false })
    },
    toggleToolPanel: () => {
      set((state) => ({
        isToolPanelOpen: !state.isToolPanelOpen,
        isToolSheetOpen: false,
      }))
    },
    closeToolPanel: () => {
      set({ isToolPanelOpen: false })
    },
    openMessageSheet: (activeMessage) => {
      set({ activeMessage, isMessageSheetOpen: true })
    },
    closeMessageSheet: () => {
      set({ isMessageSheetOpen: false })
    },
    setFollowingLatest: (isFollowingLatest) => {
      set({ isFollowingLatest })
    },
    toggleComposerMode: () => {
      set((state) => ({
        composerMode: state.composerMode === 'voice' ? 'text' : 'voice',
      }))
    },
    startVoiceRecording: () => {
      set({ isVoiceRecording: true, isVoiceCancelHint: false, voiceElapsedSeconds: 0 })
    },
    setVoiceCancelHint: (isVoiceCancelHint) => {
      set({ isVoiceCancelHint })
    },
    setVoiceElapsedSeconds: (voiceElapsedSeconds) => {
      set({ voiceElapsedSeconds })
    },
    resetVoice: () => {
      set({
        isVoiceRecording: false,
        isVoiceCancelHint: false,
        voiceElapsedSeconds: 0,
      })
    },
  }))
}
