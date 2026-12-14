import Taro, { useDidShow } from '@tarojs/taro'
import { useEffect, useState } from 'react'
import { NavigateType, Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'

import type { ConversationView } from '../models/chat-view-model'
import {
  CHAT_LIST_PAGE_COPY,
  filterConversations,
  organizeConversationViews,
  parseChatListPrefs,
  type ChatListPageController,
  type ChatListPrefs,
} from '../models/chat-list-page.model'
import { createChatListPageStore } from '../store/chat-list-page.store'
import { useChatController } from './useChatController'
import { useConversationListModel } from './useConversationListModel'

const CHAT_LIST_PREFS_KEY_PREFIX = 'chat-list:prefs:'

function readStoredPrefs(storageKey: string): ChatListPrefs {
  const stored: unknown = Taro.getStorageSync(storageKey)
  return parseChatListPrefs(stored)
}

function writeStoredPrefs(storageKey: string, prefs: ChatListPrefs): void {
  Taro.setStorageSync(storageKey, {
    pinnedConversationIds: [...prefs.pinnedConversationIds],
    unreadConversationIds: [...prefs.unreadConversationIds],
    hiddenConversationIds: [...prefs.hiddenConversationIds],
  })
}

export function useChatListPage(): ChatListPageController {
  const user = useRequireAuth()
  const userId = user?.id ?? null
  const chatController = useChatController()
  const listModel = useConversationListModel()
  const [pageStore] = useState(() => createChatListPageStore())
  const searchQuery = useStore(pageStore, (state) => state.searchQuery)
  const expandedConversationId = useStore(pageStore, (state) => state.expandedConversationId)
  const pinnedConversationIds = useStore(pageStore, (state) => state.pinnedConversationIds)
  const unreadConversationIds = useStore(pageStore, (state) => state.unreadConversationIds)
  const hiddenConversationIds = useStore(pageStore, (state) => state.hiddenConversationIds)
  const isLoadingMoreConversations = useStore(
    pageStore,
    (state) => state.isLoadingMoreConversations,
  )

  useDidShow(() => {
    if (user === null) {
      return
    }
    void Taro.pageScrollTo({ scrollTop: 0, duration: 0 })
    void chatController.loadConversations()
  })

  useEffect(() => {
    if (userId === null) {
      return
    }
    const storageKey = `${CHAT_LIST_PREFS_KEY_PREFIX}${userId}`
    pageStore.getState().hydrateChatListPrefs(readStoredPrefs(storageKey))
    const unsubscribe = pageStore.subscribe(() => {
      writeStoredPrefs(storageKey, pageStore.getState())
    })
    return unsubscribe
  }, [pageStore, userId])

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
    pageStore.getState().setConversationUnread(conversationId, false)
    void chatController.loadMessages(conversationId)
    void Router.navigate(
      { url: '/package-chat/pages/chat/detail' },
      { params: { entry: 'history', conversationId } },
    )
  }

  const reloadConversations = () => {
    if (user !== null) {
      void chatController.loadConversations()
    }
  }

  const loadMoreConversations = async () => {
    if (pageStore.getState().isLoadingMoreConversations) {
      return
    }
    pageStore.getState().setIsLoadingMoreConversations(true)
    try {
      const didLoad = await chatController.loadMoreConversations()
      if (!didLoad) {
        await Taro.showToast({ title: CHAT_LIST_PAGE_COPY.loadMoreFailed, icon: 'none' })
      }
    } finally {
      pageStore.getState().setIsLoadingMoreConversations(false)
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
      return
    }
    pageStore.getState().forgetConversationId(conversation.id)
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

  const toggleConversationSwipe = (conversationId: string) => {
    const current = pageStore.getState().expandedConversationId
    pageStore
      .getState()
      .setExpandedConversationId(current === conversationId ? null : conversationId)
  }

  const collapseConversationSwipe = () => {
    pageStore.getState().setExpandedConversationId(null)
  }

  const togglePinnedConversation = (conversationId: string) => {
    pageStore.getState().togglePinnedConversationId(conversationId)
  }

  const setConversationUnread = (conversationId: string, unread: boolean) => {
    pageStore.getState().setConversationUnread(conversationId, unread)
  }

  const hideConversation = (conversation: ConversationView) => {
    pageStore.getState().hideConversationId(conversation.id)
    void Taro.showToast({ title: CHAT_LIST_PAGE_COPY.hideToast, icon: 'none' })
  }

  const restoreConversation = (conversationId: string) => {
    pageStore.getState().restoreConversationId(conversationId)
    void Taro.showToast({ title: CHAT_LIST_PAGE_COPY.restoreToast, icon: 'none' })
  }

  const display = organizeConversationViews(listModel.conversations, {
    pinnedConversationIds,
    unreadConversationIds,
    hiddenConversationIds,
  })

  const openHiddenConversations = () => {
    const hidden = display.hiddenConversations
    if (hidden.length === 0) {
      return
    }
    void Taro.showActionSheet({
      itemList: hidden.map((conversation) => conversation.title),
    })
      .then((sheet) => {
        const target = hidden[sheet.tapIndex]
        if (target !== undefined) {
          restoreConversation(target.id)
        }
      })
      .catch(() => undefined)
  }

  const updateQuery = (nextQuery: string) => {
    pageStore.getState().setSearchQuery(nextQuery)
    pageStore.getState().setExpandedConversationId(null)
  }

  const filteredConversations = filterConversations(display.conversations, searchQuery)
  const hasQuery = searchQuery.trim().length > 0
  const isSettled =
    listModel.conversationPhase === 'ready' || listModel.conversationPhase === 'empty'

  return {
    model: {
      ...listModel,
      query: searchQuery,
      isLoadingMoreConversations,
      conversations: filteredConversations,
      isSearchEmpty: isSettled && hasQuery && filteredConversations.length === 0,
      isListEmpty:
        isSettled &&
        !hasQuery &&
        filteredConversations.length === 0 &&
        display.hiddenConversations.length === 0,
      expandedConversationId,
      pinnedConversationIds,
      unreadConversationIds,
      hiddenConversations: display.hiddenConversations,
    },
    actions: {
      startNewConversation,
      openHistoryConversation,
      manageConversation,
      reloadConversations,
      loadMoreConversations: () => {
        void loadMoreConversations()
      },
      updateQuery,
      toggleConversationSwipe,
      collapseConversationSwipe,
      togglePinnedConversation,
      setConversationUnread,
      hideConversation,
      restoreConversation,
      openHiddenConversations,
      deleteConversation: (conversation) => {
        void deleteConversation(conversation)
      },
    },
  }
}
