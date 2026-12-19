import { useCallback, useEffect, useRef, useState } from 'react'
import Taro from '@tarojs/taro'
import { useStore } from 'zustand'

import {
  CHAT_COMPOSER_COPY,
  CHAT_VOICE,
  type ChatActionSheetAction,
  type ChatComposerMode,
  type ChatInputEvent,
  type ChatTouchEvent,
} from '../../models/chat-composer.model'
import { createChatComposerStore } from '../../stores/chat-composer.store'
import type {
  ChatComposerActions,
  ChatComposerController,
  ChatComposerModel,
  ChatComposerProps,
} from '../models/chat-composer.model'

export function useChatComposer(props: ChatComposerProps): ChatComposerController {
  const {
    runState = 'idle',
    placeholder = CHAT_COMPOSER_COPY.inputPlaceholder,
    initialDraft = '',
    contextBar,
    composerNotice,
    disclaimer,
    toolActions = [],
    toolsPanel,
    attachments = [],
    onSubmit,
    onStop,
    onToolAction,
    onVoiceSubmit,
    onRemoveAttachment,
  } = props

  const [composerStore] = useState(() => createChatComposerStore(initialDraft))
  const draft = useStore(composerStore, (state) => state.draft)
  const isWaitingForSubmit = useStore(composerStore, (state) => state.isWaitingForSubmit)
  const isToolSheetOpen = useStore(composerStore, (state) => state.isToolSheetOpen)
  const isToolPanelOpen = useStore(composerStore, (state) => state.isToolPanelOpen)
  const composerMode = useStore(composerStore, (state) => state.composerMode)
  const isVoiceRecording = useStore(composerStore, (state) => state.isVoiceRecording)
  const isVoiceCancelHint = useStore(composerStore, (state) => state.isVoiceCancelHint)
  const voiceElapsedSeconds = useStore(composerStore, (state) => state.voiceElapsedSeconds)
  const voiceStartRef = useRef<{ startY: number; startedAt: number } | null>(null)
  const voiceCancelRef = useRef(false)
  const voiceTimerRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const recorderRef = useRef<ReturnType<typeof Taro.getRecorderManager> | null>(null)
  const voiceActiveRef = useRef(false)
  const voiceSubmitPendingRef = useRef(false)
  const voiceDiscardRef = useRef(false)
  const onVoiceSubmitRef = useRef(onVoiceSubmit)

  const isRunning = runState === 'running'
  const isStopping = runState === 'stopping'
  const isSubmitting = isWaitingForSubmit || runState === 'submitting'
  const canUseTools = runState === 'idle'
  const canSubmit = canUseTools && (draft.trim().length > 0 || attachments.length > 0)

  const showToolUnavailable = () => {
    void Taro.showToast({ title: CHAT_COMPOSER_COPY.toolUnavailable, icon: 'none' })
  }

  const submit = async () => {
    if (composerStore.getState().isSubmittingRequest || !canSubmit) {
      return
    }
    const content = draft.trim()
    composerStore.getState().startSubmit()
    try {
      const didAccept = await onSubmit(content)
      if (didAccept !== false) {
        composerStore.getState().setDraft('')
        composerStore.getState().closeToolPanel()
      }
    } finally {
      composerStore.getState().finishSubmit()
    }
  }

  const handleInput = (event: ChatInputEvent) => {
    composerStore.getState().setDraft(event.detail.value)
  }

  const handlePrimaryAction = () => {
    if (isRunning) {
      onStop?.()
      return
    }
    void submit()
  }

  const stopVoiceTimer = useCallback(() => {
    if (voiceTimerRef.current !== null) {
      clearInterval(voiceTimerRef.current)
      voiceTimerRef.current = null
    }
  }, [])

  const resetVoiceState = useCallback(() => {
    stopVoiceTimer()
    voiceStartRef.current = null
    voiceCancelRef.current = false
    composerStore.getState().resetVoice()
  }, [composerStore, stopVoiceTimer])

  useEffect(() => stopVoiceTimer, [stopVoiceTimer])

  useEffect(() => {
    onVoiceSubmitRef.current = onVoiceSubmit
  }, [onVoiceSubmit])

  useEffect(() => {
    let manager: ReturnType<typeof Taro.getRecorderManager>
    try {
      manager = Taro.getRecorderManager()
    } catch {
      return
    }
    recorderRef.current = manager
    manager.onStop((result) => {
      const didRecord = voiceActiveRef.current
      const isPending = voiceSubmitPendingRef.current
      const isDiscarded = voiceDiscardRef.current
      voiceActiveRef.current = false
      voiceSubmitPendingRef.current = false
      voiceDiscardRef.current = false
      resetVoiceState()
      if (isDiscarded || (!isPending && !didRecord)) {
        return
      }
      if (result.tempFilePath.length === 0 || result.fileSize <= 0) {
        void Taro.showToast({ title: CHAT_COMPOSER_COPY.voiceRecordFailed, icon: 'none' })
        return
      }
      const durationMs = Math.max(0, Math.round(result.duration))
      if (durationMs < CHAT_VOICE.minDurationMs) {
        void Taro.showToast({ title: CHAT_COMPOSER_COPY.voiceTooShort, icon: 'none' })
        return
      }
      onVoiceSubmitRef.current?.({
        tempFilePath: result.tempFilePath,
        durationMs,
      })
    })
    manager.onError(() => {
      const didRecord = voiceActiveRef.current
      voiceActiveRef.current = false
      voiceSubmitPendingRef.current = false
      voiceDiscardRef.current = false
      resetVoiceState()
      if (didRecord) {
        void Taro.showToast({ title: CHAT_COMPOSER_COPY.voiceRecordFailed, icon: 'none' })
      }
    })
    manager.onInterruptionBegin(() => {
      voiceActiveRef.current = false
      voiceSubmitPendingRef.current = false
      voiceDiscardRef.current = true
      resetVoiceState()
    })
  }, [composerStore, resetVoiceState])

  const handleToggleTools = () => {
    if (!canUseTools) {
      void Taro.showToast({ title: CHAT_COMPOSER_COPY.generating, icon: 'none' })
      return
    }
    if (toolsPanel !== undefined) {
      composerStore.getState().toggleToolPanel()
      return
    }
    composerStore.getState().openToolSheet()
  }

  const handleToggleVoiceMode = () => {
    if (!canUseTools) {
      void Taro.showToast({ title: CHAT_COMPOSER_COPY.generating, icon: 'none' })
      return
    }
    resetVoiceState()
    composerStore.getState().closeToolPanel()
    composerStore.getState().toggleComposerMode()
  }

  const handleVoiceTouchStart = (event: ChatTouchEvent) => {
    if (!canUseTools || composerMode !== 'voice') {
      return
    }
    const startY = event.touches?.[0]?.clientY
    if (startY === undefined) {
      return
    }
    voiceStartRef.current = { startY, startedAt: Date.now() }
    voiceCancelRef.current = false
    voiceSubmitPendingRef.current = false
    voiceDiscardRef.current = false
    composerStore.getState().startVoiceRecording()
    const manager = recorderRef.current
    if (manager === null) {
      resetVoiceState()
      void Taro.showToast({ title: CHAT_COMPOSER_COPY.voiceUnavailable, icon: 'none' })
      return
    }
    try {
      manager.start({
        duration: CHAT_VOICE.maxDurationMs,
        format: 'mp3',
        sampleRate: 16000,
        numberOfChannels: 1,
        encodeBitRate: 48000,
      })
      voiceActiveRef.current = true
    } catch {
      resetVoiceState()
      void Taro.showToast({ title: CHAT_COMPOSER_COPY.voiceUnavailable, icon: 'none' })
      return
    }
    stopVoiceTimer()
    voiceTimerRef.current = setInterval(() => {
      const start = voiceStartRef.current
      if (start !== null) {
        composerStore
          .getState()
          .setVoiceElapsedSeconds(Math.floor((Date.now() - start.startedAt) / 1000))
      }
    }, CHAT_VOICE.tickMs)
  }

  const handleVoiceTouchMove = (event: ChatTouchEvent) => {
    const start = voiceStartRef.current
    const currentY = event.touches?.[0]?.clientY
    if (start === null || currentY === undefined) {
      return
    }
    const isCancel = start.startY - currentY > CHAT_VOICE.cancelDistancePx
    voiceCancelRef.current = isCancel
    composerStore.getState().setVoiceCancelHint(isCancel)
  }

  const finishVoiceTouch = (isCancelledByUser: boolean) => {
    const start = voiceStartRef.current
    if (start === null) {
      return
    }
    const isCancelled = isCancelledByUser || voiceCancelRef.current
    voiceSubmitPendingRef.current = !isCancelled && voiceActiveRef.current
    voiceDiscardRef.current = isCancelled
    const manager = recorderRef.current
    if (voiceActiveRef.current && manager !== null) {
      try {
        manager.stop()
      } catch {
        voiceActiveRef.current = false
        voiceSubmitPendingRef.current = false
        voiceDiscardRef.current = true
      }
    }
    resetVoiceState()
  }

  const handleVoiceTouchEnd = () => {
    finishVoiceTouch(false)
  }

  const handleVoiceTouchCancel = () => {
    finishVoiceTouch(true)
  }

  const handleRemoveAttachment = (attachmentId: string) => {
    onRemoveAttachment?.(attachmentId)
  }

  const handleToolSheetClose = () => {
    composerStore.getState().closeToolSheet()
  }

  const handleToolActionSelect = (action: ChatActionSheetAction) => {
    composerStore.getState().closeToolSheet()
    if (typeof action.value !== 'string') {
      return
    }
    if (onToolAction === undefined) {
      showToolUnavailable()
      return
    }
    onToolAction(action.value)
  }

  const effectiveComposerMode: ChatComposerMode = canUseTools ? composerMode : 'text'

  const model: ChatComposerModel = {
    draft,
    placeholder,
    isRunning,
    isStopping,
    isSubmitting,
    canUseTools,
    canSubmit,
    shouldShowCount: draft.length >= CHAT_COMPOSER_COPY.charCountThreshold,
    contextBar,
    composerNotice,
    disclaimer,
    toolActions,
    toolSheetActions: toolActions.map((action) => ({
      name: action.label,
      ...(action.subname === undefined ? {} : { subname: action.subname }),
      value: action.id,
    })),
    toolsPanel,
    isToolPanelOpen,
    hasToolPanel: toolsPanel !== undefined || toolActions.length > 0,
    isToolSheetOpen,
    attachments,
    composerMode: effectiveComposerMode,
    isVoiceRecording,
    isVoiceCancelHint,
    voiceElapsedSeconds,
  }

  const actions: ChatComposerActions = {
    handleInput,
    handlePrimaryAction,
    handleToggleTools,
    handleToolSheetClose,
    handleToolActionSelect,
    handleToggleVoiceMode,
    handleVoiceTouchStart,
    handleVoiceTouchMove,
    handleVoiceTouchEnd,
    handleVoiceTouchCancel,
    handleRemoveAttachment,
  }

  return { model, actions }
}
