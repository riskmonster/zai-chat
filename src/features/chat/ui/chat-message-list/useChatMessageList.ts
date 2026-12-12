import Taro from '@tarojs/taro'

import { formatMessageDayLabel } from '../../model/chat-view-model'

import { CHAT_MESSAGE_LIST_COPY } from './ChatMessageList.model'
import type {
  ChatMessageListActions,
  ChatMessageListModel,
  ChatMessageListProps,
} from './ChatMessageList.model'

export function useChatMessageList({
  messages,
  isLoading,
  canRetry,
  errorMessage,
  onRetry,
  onSelectSuggestion,
}: ChatMessageListProps): ChatMessageListModel & ChatMessageListActions {
  const latestAssistant = [...messages].reverse().find((message) => message.role === 'assistant')

  return {
    messages,
    isLoading,
    isEmpty: messages.length === 0,
    canRetry,
    errorMessage: errorMessage ?? CHAT_MESSAGE_LIST_COPY.retryFallback,
    dateLabel: formatMessageDayLabel(messages),
    latestAssistantId: latestAssistant?.id ?? null,
    handleRetry: () => {
      if (canRetry) {
        onRetry()
      }
    },
    handleCopy: (text) => {
      void (async () => {
        try {
          await Taro.setClipboardData({ data: text })
          await Taro.showToast({ title: CHAT_MESSAGE_LIST_COPY.copied, icon: 'none' })
        } catch {
          await Taro.showToast({ title: CHAT_MESSAGE_LIST_COPY.copyFailed, icon: 'none' })
        }
      })()
    },
    handleSpeak: () => {
      void Taro.showToast({ title: CHAT_MESSAGE_LIST_COPY.speakUnavailable, icon: 'none' })
    },
    handleShare: () => {
      void (async () => {
        try {
          await Taro.showShareMenu({
            withShareTicket: true,
          })
          await Taro.showToast({ title: CHAT_MESSAGE_LIST_COPY.shareHint, icon: 'none' })
        } catch {
          await Taro.showToast({ title: CHAT_MESSAGE_LIST_COPY.shareHint, icon: 'none' })
        }
      })()
    },
    handleSelectSuggestion: (prompt) => {
      onSelectSuggestion(prompt)
    },
  }
}
