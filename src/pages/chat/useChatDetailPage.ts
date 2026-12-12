import Taro, { useRouter } from '@tarojs/taro'
import { useEffect, useRef, useState } from 'react'

import { useAuthUser } from '@/features/auth/public'
import { chatController, useChatDetailModel, type ChatSkillId } from '@/features/chat/public'

import {
  CHAT_DETAIL_PAGE_COPY,
  normalizeRouteParam,
  type ChatDetailPageController,
  type ChatDetailScrollEvent,
} from './chat-detail-page.model'

export function useChatDetailPage(): ChatDetailPageController {
  const router = useRouter()
  const user = useAuthUser()
  const routeConversationId = normalizeRouteParam(router.params.conversationId)
  const initialPrompt = normalizeRouteParam(router.params.prompt)
  const fallbackConversationId = user?.id ?? ''
  const conversationId =
    routeConversationId.length > 0 ? routeConversationId : fallbackConversationId
  const detailModel = useChatDetailModel(conversationId || null)
  const [isFollowingLatest, setIsFollowingLatest] = useState(true)
  const [scrollNonce, setScrollNonce] = useState(0)
  const lastScrollTopRef = useRef(0)
  const messageSignature = detailModel.messages
    .map(
      (message) =>
        `${message.id}:${String(message.text.length)}:${message.isStreaming ? '1' : '0'}`,
    )
    .join('|')

  useEffect(() => {
    if (user === null) {
      void Taro.reLaunch({ url: '/pages/login/index' })
      return
    }
    void Taro.setNavigationBarTitle({ title: CHAT_DETAIL_PAGE_COPY.navigationTitle })
    void chatController.loadPersistedMessages(user.id)
  }, [user])

  useEffect(() => {
    if (detailModel.messages.length > 0 && isFollowingLatest) {
      setScrollNonce((value) => value + 1)
    }
  }, [detailModel.messages.length, isFollowingLatest, messageSignature])

  const reloadMessages = () => {
    if (user !== null) {
      void chatController.loadPersistedMessages(user.id)
    }
  }

  const retryGeneration = () => {
    if (detailModel.conversationId !== null) {
      setIsFollowingLatest(true)
      void chatController.retryGeneration(detailModel.conversationId)
    }
  }

  const sendText = (text: string, skillId?: ChatSkillId | null) => {
    if (user === null) {
      return Promise.resolve(false)
    }
    setIsFollowingLatest(true)
    return chatController.sendPersistedText(user.id, text, skillId ?? null)
  }

  const sendSuggestedText = (text: string) => {
    void sendText(text, null)
  }

  const stopGeneration = () => {
    if (detailModel.conversationId !== null) {
      void chatController.stopGeneration(detailModel.conversationId)
    }
  }

  const handleScroll = (event: ChatDetailScrollEvent) => {
    const nextScrollTop = event.detail.scrollTop
    if (nextScrollTop < lastScrollTopRef.current - 8) {
      setIsFollowingLatest(false)
    }
    lastScrollTopRef.current = nextScrollTop
  }

  const jumpToLatest = () => {
    setIsFollowingLatest(true)
    setScrollNonce((value) => value + 1)
  }

  return {
    model: {
      ...detailModel,
      initialPrompt,
      scrollIntoView: `chat-bottom-${String(scrollNonce)}`,
      showJumpToLatest: !isFollowingLatest,
      composerError:
        detailModel.messages.length === 0 &&
        detailModel.runError !== null &&
        detailModel.runError.length > 0
          ? detailModel.runError
          : undefined,
    },
    actions: {
      reloadMessages,
      retryGeneration,
      sendText,
      sendSuggestedText,
      stopGeneration,
      handleScroll,
      jumpToLatest,
    },
  }
}
