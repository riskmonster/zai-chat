import { describe, expect, it } from 'vitest'

import {
  parseChatPanelEntry,
  resolveEntryConversationId,
} from '@/pages/chat/models/chat-entry.model'

const SKILL_IDS = ['wear', 'food'] as const

describe('parseChatPanelEntry', () => {
  it('parses history entry with conversation id and prompt', () => {
    const context = parseChatPanelEntry(
      { entry: 'history', conversationId: 'conv-1', prompt: '继续' },
      SKILL_IDS,
    )

    expect(context.entry).toEqual({
      kind: 'history',
      conversationId: 'conv-1',
      skillId: null,
      subSkillId: null,
      prompt: '继续',
    })
    expect(context.sessionKey).toBe('history:conv-1')
    expect(context.initialPrompt).toBe('继续')
  })

  it('parses new entry with skill preset as fresh conversation', () => {
    const context = parseChatPanelEntry({ entry: 'new', skill: 'wear' }, SKILL_IDS)

    expect(context.entry).toEqual({
      kind: 'new',
      conversationId: null,
      skillId: 'wear',
      subSkillId: null,
      prompt: '',
    })
    expect(context.sessionKey).toBe('new:skill:wear')
  })

  it('keeps sub skill param on new entry and extends session key', () => {
    const context = parseChatPanelEntry(
      { entry: 'new', skill: 'wear', sub: 'wear-commute' },
      SKILL_IDS,
    )

    expect(context.entry).toEqual({
      kind: 'new',
      conversationId: null,
      skillId: 'wear',
      subSkillId: 'wear-commute',
      prompt: '',
    })
    expect(context.sessionKey).toBe('new:skill:wear:wear-commute')
  })

  it('drops sub param when skill param is invalid', () => {
    const context = parseChatPanelEntry(
      { entry: 'new', skill: 'unknown', sub: 'wear-commute' },
      SKILL_IDS,
    )

    expect(context.entry.skillId).toBeNull()
    expect(context.entry.subSkillId).toBeNull()
    expect(context.sessionKey).toBe('new')
  })

  it('drops invalid skill param on new entry', () => {
    const context = parseChatPanelEntry({ entry: 'new', skill: 'unknown' }, SKILL_IDS)

    expect(context.entry.kind).toBe('new')
    expect(context.entry.skillId).toBeNull()
    expect(context.sessionKey).toBe('new')
  })

  it('drops invalid skill param on skill entry kind', () => {
    const context = parseChatPanelEntry({ entry: 'skill', skill: 'wear' }, SKILL_IDS)

    expect(context.entry).toEqual({
      kind: 'new',
      conversationId: null,
      skillId: 'wear',
      subSkillId: null,
      prompt: '',
    })
    expect(context.sessionKey).toBe('new:skill:wear')
  })

  it('falls back to new for history without conversation id', () => {
    const context = parseChatPanelEntry({ entry: 'history' }, SKILL_IDS)

    expect(context.entry.kind).toBe('new')
  })

  it('falls back to new for missing or invalid entry param', () => {
    expect(parseChatPanelEntry({}, SKILL_IDS).entry.kind).toBe('new')
    expect(parseChatPanelEntry({ entry: 'bogus' }, SKILL_IDS).entry.kind).toBe('new')
  })

  it('decodes encoded params', () => {
    const context = parseChatPanelEntry({ entry: 'new', prompt: '%E4%BD%A0%E5%A5%BD' }, SKILL_IDS)

    expect(context.initialPrompt).toBe('你好')
  })
})

describe('resolveEntryConversationId', () => {
  it('resolves per entry kind', () => {
    expect(
      resolveEntryConversationId({
        kind: 'history',
        conversationId: 'conv-9',
        skillId: null,
        subSkillId: null,
        prompt: '',
      }),
    ).toBe('conv-9')
    expect(
      resolveEntryConversationId({
        kind: 'new',
        conversationId: null,
        skillId: 'wear',
        subSkillId: null,
        prompt: '',
      }),
    ).toBeNull()
  })
})
