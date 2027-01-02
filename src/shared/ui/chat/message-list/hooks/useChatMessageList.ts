import { useEffect, useRef, useState } from 'react'
import { useStore } from 'zustand'

import type { ChatActionSheetAction } from '../../models/chat-composer.model'
import type { ChatMessage } from '../../models/chat-message.model'

import { createChatMessageListStore } from '../../stores/chat-message-list.store'
import type {
  ChatMessageListActions,
  ChatMessageListController,
  ChatMessageListModel,
  ChatMessageListProps,
} from '../models/chat-message-list.model'
import { CHAT_THINKING, resolveChatMessageLayoutMode } from '../../models/chat-message.model'

const SCROLL_UNFOLLOW_THRESHOLD = 8

export function useChatMessageList(props: ChatMessageListProps): ChatMessageListController {
  const {
    messages,
    isLoading = false,
    notice,
    listHeader,
    listFooter,
    emptyContent,
    resolveMessageActions,
    onMessageAction,
  } = props

  const [listStore] = useState(() => createChatMessageListStore())
  const isMessageSheetOpen = useStore(listStore, (state) => state.isMessageSheetOpen)
  const activeMessage = useStore(listStore, (state) => state.activeMessage)
  const isFollowingLatest = useStore(listStore, (state) => state.isFollowingLatest)
  const thinkingSeconds = useStore(listStore, (state) => state.thinkingSeconds)
  const thinkingDurations = useStore(listStore, (state) => state.thinkingDurations)
  const lastScrollTopRef = useRef(0)
  const previousThinkingIdRef = useRef<string | null>(null)

  const isEmpty = messages.length === 0
  const thinkingMessageId = messages.find((message) => message.isThinking === true)?.id

  useEffect(() => {
    if (thinkingMessageId !== undefined) {
      if (previousThinkingIdRef.current === null) {
        listStore.getState().startThinkingProgress()
      }
      previousThinkingIdRef.current = thinkingMessageId
      const timer = setInterval(() => {
        listStore.getState().tickThinkingProgress()
      }, CHAT_THINKING.tickMs)
      return () => {
        clearInterval(timer)
      }
    }
    const finishedThinkingId = previousThinkingIdRef.current
    previousThinkingIdRef.current = null
    if (finishedThinkingId !== null) {
      listStore.getState().finishThinkingProgress(finishedThinkingId)
    }
    return undefined
  }, [thinkingMessageId, listStore])

  const messageViews = messages.map((message, index) => {
    const previous = messages[index - 1]
    const thinkingDuration = thinkingDurations[message.id]
    return {
      ...message,
      ...(thinkingDuration !== undefined ? { thinkingSeconds: thinkingDuration } : {}),
      showAvatar: message.role === 'assistant' && previous?.role !== 'assistant',
      layoutMode: resolveChatMessageLayoutMode(message),
    }
  })

  const lastMessage = messages[messages.length - 1]
  const scrollAnchor =
    isFollowingLatest && lastMessage !== undefined
      ? `${lastMessage.id}:${String(lastMessage.text.length)}:${lastMessage.isStreaming === true ? '1' : '0'}`
      : 'hold'
  const scrollIntoView = `chat-messages-bottom-${scrollAnchor}`

  const handleMessageLongPress = (message: ChatMessage) => {
    const actions = resolveMessageActions?.(message) ?? []
    if (actions.length === 0) {
      return
    }
    listStore.getState().openMessageSheet(message)
  }

  const handleMessageSheetClose = () => {
    listStore.getState().closeMessageSheet()
  }

  const handleMessageActionSelect = (action: ChatActionSheetAction) => {
    listStore.getState().closeMessageSheet()
    if (activeMessage === null || typeof action.value !== 'string') {
      return
    }
    onMessageAction?.(activeMessage.id, action.value)
  }

  const handleScroll = (event: { detail: { scrollTop: number } }) => {
    const nextScrollTop = event.detail.scrollTop
    if (nextScrollTop < lastScrollTopRef.current - SCROLL_UNFOLLOW_THRESHOLD) {
      listStore.getState().setFollowingLatest(false)
    }
    lastScrollTopRef.current = nextScrollTop
  }

  const jumpToLatest = () => {
    listStore.getState().setFollowingLatest(true)
  }

  const activeActions = activeMessage === null ? [] : (resolveMessageActions?.(activeMessage) ?? [])

  const model: ChatMessageListModel = {
    messages: messageViews,
    isLoading,
    isEmpty,
    notice,
    listHeader,
    listFooter,
    emptyContent,
    scrollIntoView,
    showJumpToLatest: !isFollowingLatest,
    isMessageSheetOpen,
    activeMessage,
    messageActions: activeActions,
    messageSheetActions: activeActions.map((action) => ({
      name: action.label,
      value: action.id,
    })),
    thinkingSeconds,
  }

  const actions: ChatMessageListActions = {
    handleMessageLongPress,
    handleMessageSheetClose,
    handleMessageActionSelect,
    handleScroll,
    jumpToLatest,
  }

  return { model, actions }
}
