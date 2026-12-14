import { describe, expect, it } from 'vitest'

import { createChatListPageStore } from '@/pages/chat/store/chat-list-page.store'

describe('chatListPageStore', () => {
  it('toggles expanded swipe cell exclusively', () => {
    const store = createChatListPageStore()

    store.getState().setExpandedConversationId('conv-1')
    expect(store.getState().expandedConversationId).toBe('conv-1')

    store.getState().setExpandedConversationId('conv-2')
    expect(store.getState().expandedConversationId).toBe('conv-2')

    store.getState().setExpandedConversationId(null)
    expect(store.getState().expandedConversationId).toBeNull()
  })

  it('toggles pinned conversations', () => {
    const store = createChatListPageStore()

    store.getState().togglePinnedConversationId('conv-1')
    expect(store.getState().pinnedConversationIds).toEqual(['conv-1'])

    store.getState().togglePinnedConversationId('conv-2')
    expect(store.getState().pinnedConversationIds).toEqual(['conv-1', 'conv-2'])

    store.getState().togglePinnedConversationId('conv-1')
    expect(store.getState().pinnedConversationIds).toEqual(['conv-2'])
  })

  it('sets and clears unread flag idempotently', () => {
    const store = createChatListPageStore()

    store.getState().setConversationUnread('conv-1', true)
    store.getState().setConversationUnread('conv-1', true)
    expect(store.getState().unreadConversationIds).toEqual(['conv-1'])

    store.getState().setConversationUnread('conv-1', false)
    store.getState().setConversationUnread('conv-1', false)
    expect(store.getState().unreadConversationIds).toEqual([])
  })

  it('hides conversation and clears pin/unread/expanded state', () => {
    const store = createChatListPageStore()

    store.getState().togglePinnedConversationId('conv-1')
    store.getState().setConversationUnread('conv-1', true)
    store.getState().setExpandedConversationId('conv-1')

    store.getState().hideConversationId('conv-1')
    expect(store.getState().hiddenConversationIds).toEqual(['conv-1'])
    expect(store.getState().pinnedConversationIds).toEqual([])
    expect(store.getState().unreadConversationIds).toEqual([])
    expect(store.getState().expandedConversationId).toBeNull()
  })

  it('restores hidden conversation without touching other prefs', () => {
    const store = createChatListPageStore()

    store.getState().hideConversationId('conv-1')
    store.getState().togglePinnedConversationId('conv-2')

    store.getState().restoreConversationId('conv-1')
    expect(store.getState().hiddenConversationIds).toEqual([])
    expect(store.getState().pinnedConversationIds).toEqual(['conv-2'])
  })

  it('forgets conversation from all local prefs', () => {
    const store = createChatListPageStore()

    store.getState().togglePinnedConversationId('conv-1')
    store.getState().setConversationUnread('conv-1', true)
    store.getState().hideConversationId('conv-1')
    store.getState().setExpandedConversationId('conv-2')

    store.getState().forgetConversationId('conv-1')
    expect(store.getState().pinnedConversationIds).toEqual([])
    expect(store.getState().unreadConversationIds).toEqual([])
    expect(store.getState().hiddenConversationIds).toEqual([])
    expect(store.getState().expandedConversationId).toBe('conv-2')
  })

  it('toggles load-more flag', () => {
    const store = createChatListPageStore()

    expect(store.getState().isLoadingMoreConversations).toBe(false)
    store.getState().setIsLoadingMoreConversations(true)
    expect(store.getState().isLoadingMoreConversations).toBe(true)
    store.getState().setIsLoadingMoreConversations(false)
    expect(store.getState().isLoadingMoreConversations).toBe(false)
  })

  it('hydrates prefs from storage snapshot', () => {
    const store = createChatListPageStore()

    store.getState().hydrateChatListPrefs({
      pinnedConversationIds: ['conv-9'],
      unreadConversationIds: ['conv-8'],
      hiddenConversationIds: ['conv-7'],
    })
    expect(store.getState().pinnedConversationIds).toEqual(['conv-9'])
    expect(store.getState().unreadConversationIds).toEqual(['conv-8'])
    expect(store.getState().hiddenConversationIds).toEqual(['conv-7'])
  })
})
