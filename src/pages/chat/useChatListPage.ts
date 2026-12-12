import Taro, { useDidShow } from '@tarojs/taro'

import { useAuthUser } from '@/features/auth/public'
import {
  chatController,
  useConversationListModel,
  type ConversationView,
} from '@/features/chat/public'

import {
  CHAT_LIST_PAGE_COPY,
  CHAT_STARTERS,
  type ChatListPageController,
} from './chat-list-page.model'

export function useChatListPage(): ChatListPageController {
  const user = useAuthUser()
  const model = useConversationListModel()

  useDidShow(() => {
    if (user === null) {
      void Taro.reLaunch({ url: '/pages/login/index' })
      return
    }
    void Taro.pageScrollTo({ scrollTop: 0, duration: 0 })
    void chatController.loadDefaultConversation(user.id)
  })

  const startNewConversation = (prompt?: string) => {
    if (user === null) {
      void Taro.reLaunch({ url: '/pages/login/index' })
      return
    }
    const query =
      prompt !== undefined && prompt.length > 0 ? `?prompt=${encodeURIComponent(prompt)}` : ''
    const separator = query.length > 0 ? '&' : '?'
    void Taro.navigateTo({
      url: `/pages/chat/detail${query}${separator}conversationId=${encodeURIComponent(user.id)}`,
    })
  }

  const openHistoryConversation = (conversationId: string) => {
    if (user === null) {
      void Taro.reLaunch({ url: '/pages/login/index' })
      return
    }
    void chatController.loadPersistedMessages(user.id)
    void Taro.navigateTo({
      url: `/pages/chat/detail?conversationId=${encodeURIComponent(conversationId)}`,
    })
  }

  const reloadConversations = () => {
    if (user !== null) {
      void chatController.loadDefaultConversation(user.id)
    }
  }

  const renameConversation = async (conversation: ConversationView) => {
    const result = await Taro.showModal({
      title: CHAT_LIST_PAGE_COPY.renameTitle,
      editable: true,
      placeholderText: CHAT_LIST_PAGE_COPY.renamePlaceholder,
      content: conversation.title,
    })
    if (!result.confirm) {
      return
    }
    const title = (result.content ?? '').trim()
    if (title.length === 0 || title === conversation.title) {
      return
    }
    const didRename = await chatController.renameConversation(conversation.id, title)
    if (!didRename) {
      await Taro.showToast({ title: CHAT_LIST_PAGE_COPY.manageFailed, icon: 'none' })
    }
  }

  const deleteConversation = async (conversation: ConversationView) => {
    const result = await Taro.showModal({
      title: CHAT_LIST_PAGE_COPY.deleteTitle,
      content: CHAT_LIST_PAGE_COPY.deleteMessage,
      confirmText: CHAT_LIST_PAGE_COPY.confirmDelete,
      cancelText: CHAT_LIST_PAGE_COPY.cancel,
      confirmColor: '#ee0a24',
    })
    if (!result.confirm) {
      return
    }
    const didDelete = await chatController.deleteConversation(conversation.id)
    if (!didDelete) {
      await Taro.showToast({ title: CHAT_LIST_PAGE_COPY.manageFailed, icon: 'none' })
    }
  }

  const manageConversation = (conversation: ConversationView) => {
    void Taro.showActionSheet({
      itemList: [CHAT_LIST_PAGE_COPY.renameAction, CHAT_LIST_PAGE_COPY.deleteAction],
    }).then((sheet) => {
      if (sheet.tapIndex === 0) {
        void renameConversation(conversation)
      } else if (sheet.tapIndex === 1) {
        void deleteConversation(conversation)
      }
    })
  }

  return {
    model,
    suggestions: CHAT_STARTERS,
    actions: {
      startNewConversation,
      openHistoryConversation,
      manageConversation,
      reloadConversations,
    },
  }
}
