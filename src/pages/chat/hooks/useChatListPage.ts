import Taro, { useDidShow } from '@tarojs/taro'
import { useState } from 'react'
import { NavigateType, Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'

import type { ConversationView } from '../models/chat-view-model'
import {
  CHAT_LIST_PAGE_COPY,
  filterConversations,
  type ChatListPageController,
} from '../models/chat-list-page.model'
import { createChatListPageStore } from '../store/chat-list-page.store'
import { useChatController } from './useChatController'
import { useConversationListModel } from './useConversationListModel'

export function useChatListPage(): ChatListPageController {
  const user = useRequireAuth()
  const chatController = useChatController()
  const listModel = useConversationListModel()
  const [pageStore] = useState(() => createChatListPageStore())
  const searchQuery = useStore(pageStore, (state) => state.searchQuery)

  useDidShow(() => {
    if (user === null) {
      return
    }
    void Taro.pageScrollTo({ scrollTop: 0, duration: 0 })
    void chatController.loadDefaultConversation(user.id)
  })

  const startNewConversation = (prompt?: string) => {
    if (user === null) {
      void Router.toLogin({ type: NavigateType.reLaunch })
      return
    }
    void Router.navigate(
      { url: '/package-chat/pages/chat/detail' },
      {
        params: {
          entry: 'new',
          ...(prompt !== undefined && prompt.length > 0 ? { prompt } : {}),
        },
      },
    )
  }

  const openHistoryConversation = (conversationId: string) => {
    if (user === null) {
      void Router.toLogin({ type: NavigateType.reLaunch })
      return
    }
    void chatController.loadMessages(conversationId)
    void Router.navigate(
      { url: '/package-chat/pages/chat/detail' },
      { params: { entry: 'history', conversationId } },
    )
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

  const updateQuery = (nextQuery: string) => {
    pageStore.getState().setSearchQuery(nextQuery)
  }

  const filteredConversations = filterConversations(listModel.conversations, searchQuery)
  const hasQuery = searchQuery.trim().length > 0
  const isSettled =
    listModel.conversationPhase === 'ready' || listModel.conversationPhase === 'empty'

  return {
    model: {
      ...listModel,
      query: searchQuery,
      conversations: filteredConversations,
      isSearchEmpty: isSettled && hasQuery && filteredConversations.length === 0,
      isListEmpty: isSettled && !hasQuery && filteredConversations.length === 0,
    },
    actions: {
      startNewConversation,
      openHistoryConversation,
      manageConversation,
      reloadConversations,
      updateQuery,
    },
  }
}
