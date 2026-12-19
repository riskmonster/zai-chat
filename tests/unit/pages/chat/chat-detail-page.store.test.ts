import { describe, expect, it } from 'vitest'

import { createChatDetailPageStore } from '@/pages/chat/store/chat-detail-page.store'

describe('chatDetailPageStore', () => {
  it('tracks the lazily created session conversation', () => {
    const store = createChatDetailPageStore()

    expect(store.getState().sessionConversationId).toBeNull()
    store.getState().setSessionConversationId('conv-1')
    expect(store.getState().sessionConversationId).toBe('conv-1')
  })

  it('tracks the awaiting-reply flag for pending thinking feedback', () => {
    const store = createChatDetailPageStore()

    expect(store.getState().isAwaitingReply).toBe(false)
    store.getState().setAwaitingReply(true)
    expect(store.getState().isAwaitingReply).toBe(true)
    store.getState().setAwaitingReply(false)
    expect(store.getState().isAwaitingReply).toBe(false)
  })

  it('merges confirmed skill params cumulatively', () => {
    const store = createChatDetailPageStore()

    store.getState().mergeConfirmedParams({ destination: '成都' })
    store.getState().mergeConfirmedParams({ budget: '8000' })
    expect(store.getState().confirmedParams).toEqual({
      destination: '成都',
      budget: '8000',
    })
  })
})
