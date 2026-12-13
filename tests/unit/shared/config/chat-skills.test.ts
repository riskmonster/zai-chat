import { describe, expect, it } from 'vitest'

import { CHAT_SKILLS, resolveChatSkillPreset } from '@/shared/config/chat-skills'

describe('resolveChatSkillPreset', () => {
  it('returns undefined without a valid level-1 skill', () => {
    expect(resolveChatSkillPreset(CHAT_SKILLS, null, null)).toBeUndefined()
    expect(resolveChatSkillPreset(CHAT_SKILLS, 'unknown', null)).toBeUndefined()
  })

  it('falls back to level-1 preset without a sub skill', () => {
    const preset = resolveChatSkillPreset(CHAT_SKILLS, 'wear', null)

    expect(preset?.id).toBe('wear')
    expect(preset?.name).toBe('穿搭')
    expect(preset?.placeholder).toContain('场合')
  })

  it('resolves level-2 overrides when sub skill matches', () => {
    const preset = resolveChatSkillPreset(CHAT_SKILLS, 'wear', 'wear-commute')

    expect(preset?.id).toBe('wear')
    expect(preset?.name).toBe('穿搭 · 通勤穿搭')
    expect(preset?.placeholder).toBe('说说通勤场景、公司着装要求和天气')
    expect(preset?.suggestions).toContain('通勤一周穿搭计划')
  })

  it('ignores sub skill that does not belong to the level-1 category', () => {
    const preset = resolveChatSkillPreset(CHAT_SKILLS, 'wear', 'food-home')

    expect(preset?.name).toBe('穿搭')
    expect(preset?.placeholder).toContain('场合')
  })
})
