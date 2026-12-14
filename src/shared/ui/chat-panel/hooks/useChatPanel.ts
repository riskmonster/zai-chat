import { useCallback, useEffect, useRef, useState } from 'react'
import { useStore } from 'zustand'

import Taro from '@tarojs/taro'

import { createChatPanelStore } from '../chat-panel.store'
import {
  CHAT_PANEL_COPY,
  CHAT_PANEL_THINKING,
  CHAT_PANEL_VOICE,
  type ChatPanelActionSheetAction,
  type ChatPanelComposerMode,
  type ChatPanelController,
  type ChatPanelInputEvent,
  type ChatPanelMessage,
  type ChatPanelMessageView,
  type ChatPanelProps,
  type ChatPanelScrollEvent,
  type ChatPanelTouchEvent,
} from '../models/chat-panel.model'

const SCROLL_UNFOLLOW_THRESHOLD = 8

export function useChatPanel(props: ChatPanelProps): ChatPanelController {
  const {
    messages,
    runState = 'idle',
    isLoading = false,
    placeholder = CHAT_PANEL_COPY.inputPlaceholder,
    initialDraft = '',
    notice,
    listFooter,
    emptyContent,
    contextBar,
    composerNotice,
    disclaimer,
    toolActions = [],
    toolsPanel,
    attachments = [],
    resolveMessageActions,
    onSubmit,
    onStop,
    onToolAction,
    onMessageAction,
    onVoiceSubmit,
    onRemoveAttachment,
    className = '',
  } = props

  const [panelStore] = useState(() => createChatPanelStore(initialDraft))
  const draft = useStore(panelStore, (state) => state.draft)
  const isWaitingForSubmit = useStore(panelStore, (state) => state.isWaitingForSubmit)
  const isToolSheetOpen = useStore(panelStore, (state) => state.isToolSheetOpen)
  const isToolPanelOpen = useStore(panelStore, (state) => state.isToolPanelOpen)
  const isMessageSheetOpen = useStore(panelStore, (state) => state.isMessageSheetOpen)
  const activeMessage = useStore(panelStore, (state) => state.activeMessage)
  const isFollowingLatest = useStore(panelStore, (state) => state.isFollowingLatest)
  const composerMode = useStore(panelStore, (state) => state.composerMode)
  const isVoiceRecording = useStore(panelStore, (state) => state.isVoiceRecording)
  const isVoiceCancelHint = useStore(panelStore, (state) => state.isVoiceCancelHint)
  const voiceElapsedSeconds = useStore(panelStore, (state) => state.voiceElapsedSeconds)
  const thinkingPercent = useStore(panelStore, (state) => state.thinkingPercent)
  const lastScrollTopRef = useRef(0)
  const voiceStartRef = useRef<{ startY: number; startedAt: number } | null>(null)
  const voiceCancelRef = useRef(false)
  const voiceTimerRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const isRunning = runState === 'running'
  const isStopping = runState === 'stopping'
  const isSubmitting = isWaitingForSubmit || runState === 'submitting'
  const canUseTools = runState === 'idle'
  const canSubmit = canUseTools && (draft.trim().length > 0 || attachments.length > 0)

  const isEmpty = messages.length === 0
  const hasThinkingMessage = messages.some((message) => message.isThinking === true)

  useEffect(() => {
    if (!hasThinkingMessage) {
      return
    }
    panelStore.getState().startThinkingProgress()
    const timer = setInterval(() => {
      panelStore.getState().tickThinkingProgress()
    }, CHAT_PANEL_THINKING.tickMs)
    return () => {
      clearInterval(timer)
    }
  }, [hasThinkingMessage, panelStore])

  const messageViews: ChatPanelMessageView[] = messages.map((message, index) => {
    const previous = messages[index - 1]
    return {
      ...message,
      showAvatar: message.role === 'assistant' && previous?.role !== 'assistant',
    }
  })

  const lastMessage = messages[messages.length - 1]
  const scrollAnchor =
    isFollowingLatest && lastMessage !== undefined
      ? `${lastMessage.id}:${String(lastMessage.text.length)}:${lastMessage.isStreaming === true ? '1' : '0'}`
      : 'hold'
  const scrollIntoView = `chat-panel-bottom-${scrollAnchor}`

  const showToolUnavailable = () => {
    void Taro.showToast({ title: CHAT_PANEL_COPY.toolUnavailable, icon: 'none' })
  }

  const submit = async () => {
    if (panelStore.getState().isSubmittingRequest || !canSubmit) {
      return
    }
    const content = draft.trim()
    panelStore.getState().startSubmit()
    try {
      const didAccept = await onSubmit(content)
      if (didAccept !== false) {
        panelStore.getState().setDraft('')
        panelStore.getState().closeToolPanel()
      }
    } finally {
      panelStore.getState().finishSubmit()
    }
  }

  const handleInput = (event: ChatPanelInputEvent) => {
    panelStore.getState().setDraft(event.detail.value)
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
    panelStore.getState().resetVoice()
  }, [panelStore, stopVoiceTimer])

  useEffect(() => stopVoiceTimer, [stopVoiceTimer])

  const handleToggleTools = () => {
    if (!canUseTools) {
      void Taro.showToast({ title: CHAT_PANEL_COPY.generating, icon: 'none' })
      return
    }
    if (toolsPanel !== undefined) {
      panelStore.getState().toggleToolPanel()
      return
    }
    panelStore.getState().openToolSheet()
  }

  const handleToggleVoiceMode = () => {
    if (!canUseTools) {
      void Taro.showToast({ title: CHAT_PANEL_COPY.generating, icon: 'none' })
      return
    }
    resetVoiceState()
    panelStore.getState().closeToolPanel()
    panelStore.getState().toggleComposerMode()
  }

  const handleVoiceTouchStart = (event: ChatPanelTouchEvent) => {
    if (!canUseTools || composerMode !== 'voice') {
      return
    }
    const startY = event.touches?.[0]?.clientY
    if (startY === undefined) {
      return
    }
    voiceStartRef.current = { startY, startedAt: Date.now() }
    voiceCancelRef.current = false
    panelStore.getState().startVoiceRecording()
    stopVoiceTimer()
    voiceTimerRef.current = setInterval(() => {
      const start = voiceStartRef.current
      if (start !== null) {
        panelStore
          .getState()
          .setVoiceElapsedSeconds(Math.floor((Date.now() - start.startedAt) / 1000))
      }
    }, CHAT_PANEL_VOICE.tickMs)
  }

  const handleVoiceTouchMove = (event: ChatPanelTouchEvent) => {
    const start = voiceStartRef.current
    const currentY = event.touches?.[0]?.clientY
    if (start === null || currentY === undefined) {
      return
    }
    const isCancel = start.startY - currentY > CHAT_PANEL_VOICE.cancelDistancePx
    voiceCancelRef.current = isCancel
    panelStore.getState().setVoiceCancelHint(isCancel)
  }

  const finishVoiceTouch = () => {
    const start = voiceStartRef.current
    if (start === null) {
      return
    }
    const durationMs = Date.now() - start.startedAt
    const isCancelled = voiceCancelRef.current
    resetVoiceState()
    if (isCancelled) {
      return
    }
    if (durationMs < CHAT_PANEL_VOICE.minDurationMs) {
      void Taro.showToast({ title: CHAT_PANEL_COPY.voiceTooShort, icon: 'none' })
      return
    }
    onVoiceSubmit?.(durationMs)
  }

  const handleVoiceTouchEnd = () => {
    finishVoiceTouch()
  }

  const handleVoiceTouchCancel = () => {
    resetVoiceState()
  }

  const handleRemoveAttachment = (attachmentId: string) => {
    onRemoveAttachment?.(attachmentId)
  }

  const handleToolSheetClose = () => {
    panelStore.getState().closeToolSheet()
  }

  const handleToolActionSelect = (action: ChatPanelActionSheetAction) => {
    panelStore.getState().closeToolSheet()
    if (typeof action.value !== 'string') {
      return
    }
    if (onToolAction === undefined) {
      showToolUnavailable()
      return
    }
    onToolAction(action.value)
  }

  const handleMessageLongPress = (message: ChatPanelMessage) => {
    const actions = resolveMessageActions?.(message) ?? []
    if (actions.length === 0) {
      return
    }
    panelStore.getState().openMessageSheet(message)
  }

  const handleMessageSheetClose = () => {
    panelStore.getState().closeMessageSheet()
  }

  const handleMessageActionSelect = (action: ChatPanelActionSheetAction) => {
    panelStore.getState().closeMessageSheet()
    if (activeMessage === null || typeof action.value !== 'string') {
      return
    }
    onMessageAction?.(activeMessage.id, action.value)
  }

  const handleScroll = (event: ChatPanelScrollEvent) => {
    const nextScrollTop = event.detail.scrollTop
    if (nextScrollTop < lastScrollTopRef.current - SCROLL_UNFOLLOW_THRESHOLD) {
      panelStore.getState().setFollowingLatest(false)
    }
    lastScrollTopRef.current = nextScrollTop
  }

  const jumpToLatest = () => {
    panelStore.getState().setFollowingLatest(true)
  }

  const activeActions = activeMessage === null ? [] : (resolveMessageActions?.(activeMessage) ?? [])
  const effectiveComposerMode: ChatPanelComposerMode = canUseTools ? composerMode : 'text'

  return {
    model: {
      messages: messageViews,
      isLoading,
      isEmpty,
      notice,
      listFooter,
      emptyContent,
      contextBar,
      composerNotice,
      disclaimer,
      runState,
      isRunning,
      isStopping,
      isSubmitting,
      draft,
      placeholder,
      canUseTools,
      canSubmit,
      shouldShowCount: draft.length >= CHAT_PANEL_COPY.charCountThreshold,
      scrollIntoView,
      showJumpToLatest: !isFollowingLatest,
      isToolSheetOpen,
      isMessageSheetOpen,
      activeMessage,
      messageActions: activeActions,
      toolActions,
      toolSheetActions: toolActions.map((action) => ({
        name: action.label,
        ...(action.subname === undefined ? {} : { subname: action.subname }),
        value: action.id,
      })),
      messageSheetActions: activeActions.map((action) => ({
        name: action.label,
        value: action.id,
      })),
      toolsPanel,
      isToolPanelOpen,
      hasToolPanel: toolsPanel !== undefined || toolActions.length > 0,
      attachments,
      composerMode: effectiveComposerMode,
      isVoiceRecording,
      isVoiceCancelHint,
      voiceElapsedSeconds,
      thinkingPercent,
      className,
    },
    actions: {
      handleInput,
      handlePrimaryAction,
      handleToggleTools,
      handleToolSheetClose,
      handleToggleVoiceMode,
      handleVoiceTouchStart,
      handleVoiceTouchMove,
      handleVoiceTouchEnd,
      handleVoiceTouchCancel,
      handleRemoveAttachment,
      handleToolActionSelect,
      handleMessageLongPress,
      handleMessageSheetClose,
      handleMessageActionSelect,
      handleScroll,
      jumpToLatest,
    },
  }
}
