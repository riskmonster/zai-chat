import { describe, expect, it } from 'vitest'

import { createChatDetailPageStore } from '@/pages/chat/store/chat-detail-page.store'

describe('chatDetailPageStore', () => {
  it('tracks the lazily created session conversation', () => {
    const store = createChatDetailPageStore()

    expect(store.getState().sessionConversationId).toBeNull()
    store.getState().setSessionConversationId('conv-1')
    expect(store.getState().sessionConversationId).toBe('conv-1')
  })

  it('appends and removes media attachments immutably', () => {
    const store = createChatDetailPageStore()
    const first = {
      id: 'media-1',
      label: '图片',
      kind: 'image' as const,
      tempFilePath: '/tmp/a.jpg',
    }
    const second = { ...first, id: 'media-2' }

    store.getState().setMediaAttachments((current) => [...current, first])
    store.getState().setMediaAttachments((current) => [...current, second])
    expect(store.getState().mediaAttachments.map((item) => item.id)).toEqual(['media-1', 'media-2'])

    store
      .getState()
      .setMediaAttachments((current) => current.filter((item) => item.id !== 'media-1'))
    expect(store.getState().mediaAttachments.map((item) => item.id)).toEqual(['media-2'])
  })

  it('clears chat record and attachments independently', () => {
    const store = createChatDetailPageStore()

    store.getState().setChatRecord({ id: 'rec-1', name: 'a.txt', text: 'hello' })
    expect(store.getState().chatRecord?.id).toBe('rec-1')

    store.getState().setChatRecord(null)
    expect(store.getState().chatRecord).toBeNull()
  })
})
