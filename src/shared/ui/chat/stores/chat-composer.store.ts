import { createStore, type StoreApi } from 'zustand'

import type { ChatComposerMode } from '../models/chat-composer.model'

interface ChatComposerState {
  draft: string
  isWaitingForSubmit: boolean
  isSubmittingRequest: boolean
  isToolSheetOpen: boolean
  isToolPanelOpen: boolean
  composerMode: ChatComposerMode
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
  toggleComposerMode: () => void
  startVoiceRecording: () => void
  setVoiceCancelHint: (hint: boolean) => void
  setVoiceElapsedSeconds: (seconds: number) => void
  resetVoice: () => void
}

export function createChatComposerStore(initialDraft: string): StoreApi<ChatComposerState> {
  return createStore<ChatComposerState>()((set) => ({
    draft: initialDraft,
    isWaitingForSubmit: false,
    isSubmittingRequest: false,
    isToolSheetOpen: false,
    isToolPanelOpen: false,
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
