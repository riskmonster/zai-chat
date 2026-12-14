import { describe, expect, it } from 'vitest'

import {
  buildConversationSwipeActions,
  CONVERSATION_SWIPE_ACTION_ID,
  organizeConversationViews,
  parseChatListPrefs,
} from '@/pages/chat/models/chat-list-page.model'
import type { ConversationView } from '@/pages/chat/models/chat-view-model'

function conversation(id: string): ConversationView {
  return { id, title: `会话 ${id}`, preview: '预览', timeLabel: '10:00' }
}

describe('parseChatListPrefs', () => {
  it('returns empty prefs for invalid payloads', () => {
    expect(parseChatListPrefs(null)).toEqual({
      pinnedConversationIds: [],
      unreadConversationIds: [],
      hiddenConversationIds: [],
    })
    expect(parseChatListPrefs('bad')).toEqual({
      pinnedConversationIds: [],
      unreadConversationIds: [],
      hiddenConversationIds: [],
    })
  })

  it('keeps only string ids and dedupes them', () => {
    const prefs = parseChatListPrefs({
      pinnedConversationIds: ['a', 'a', 1, ''],
      unreadConversationIds: 'not-array',
      hiddenConversationIds: ['b'],
    })

    expect(prefs.pinnedConversationIds).toEqual(['a'])
    expect(prefs.unreadConversationIds).toEqual([])
    expect(prefs.hiddenConversationIds).toEqual(['b'])
  })
})

describe('organizeConversationViews', () => {
  it('moves pinned conversations to front and hides hidden ones', () => {
    const items = [conversation('a'), conversation('b'), conversation('c')]
    const display = organizeConversationViews(items, {
      pinnedConversationIds: ['c'],
      unreadConversationIds: [],
      hiddenConversationIds: ['b'],
    })

    expect(display.conversations.map((item) => item.id)).toEqual(['c', 'a'])
    expect(display.hiddenConversations.map((item) => item.id)).toEqual(['b'])
  })

  it('keeps original order inside pinned and unpinned groups', () => {
    const items = [conversation('a'), conversation('b'), conversation('c'), conversation('d')]
    const display = organizeConversationViews(items, {
      pinnedConversationIds: ['d', 'b'],
      unreadConversationIds: [],
      hiddenConversationIds: [],
    })

    expect(display.conversations.map((item) => item.id)).toEqual(['b', 'd', 'a', 'c'])
    expect(display.hiddenConversations).toEqual([])
  })
})

describe('buildConversationSwipeActions', () => {
  it('builds wechat-style actions with dynamic labels', () => {
    const actions = buildConversationSwipeActions({ isPinned: true, isUnread: true })

    expect(actions.map((action) => action.id)).toEqual([
      CONVERSATION_SWIPE_ACTION_ID.togglePin,
      CONVERSATION_SWIPE_ACTION_ID.toggleUnread,
      CONVERSATION_SWIPE_ACTION_ID.hide,
      CONVERSATION_SWIPE_ACTION_ID.delete,
    ])
    expect(actions[0]?.label).toBe('取消置顶')
    expect(actions[1]?.label).toBe('标为已读')
    expect(actions[3]?.tone).toBe('danger')
  })

  it('uses default labels for normal conversation', () => {
    const actions = buildConversationSwipeActions({ isPinned: false, isUnread: false })

    expect(actions[0]?.label).toBe('置顶')
    expect(actions[1]?.label).toBe('标为未读')
  })
})
