import { describe, expect, it } from 'vitest'

import {
  filterVisibleChatSkills,
  resolveChatSkillPreset,
  type ChatSkill,
} from '@/shared/config/chat-skills'

const SKILLS: readonly ChatSkill[] = [
  {
    id: 'wear',
    shortLabel: '穿',
    name: '穿搭',
    description: '按场合、天气和风格，给你能直接照着穿的搭配方案。',
    placeholder: '描述场合、天气，或上传想搭配的单品',
    suggestions: ['今天通勤怎么穿'],
    subSkills: [
      {
        id: 'wear-commute',
        name: '通勤穿搭',
        description: '写字楼、通勤路上与差旅场合的得体搭配。',
        placeholder: '说说通勤场景、公司着装要求和天气',
        suggestions: ['通勤一周穿搭计划'],
      },
    ],
  },
  {
    id: 'food',
    shortLabel: '食',
    name: '饮食',
    description: '围绕家常菜、聚餐与饮食习惯，给出可落地的菜单方案。',
    placeholder: '说说人数、口味、忌口或现有食材',
    suggestions: ['用现有食材做晚餐'],
    subSkills: [],
  },
]

describe('resolveChatSkillPreset', () => {
  it('returns undefined without a valid level-1 skill', () => {
    expect(resolveChatSkillPreset(SKILLS, null, null)).toBeUndefined()
    expect(resolveChatSkillPreset(SKILLS, 'unknown', null)).toBeUndefined()
  })

  it('falls back to level-1 preset without a sub skill', () => {
    const preset = resolveChatSkillPreset(SKILLS, 'wear', null)

    expect(preset?.id).toBe('wear')
    expect(preset?.name).toBe('穿搭')
    expect(preset?.placeholder).toContain('场合')
  })

  it('resolves level-2 overrides when sub skill matches', () => {
    const preset = resolveChatSkillPreset(SKILLS, 'wear', 'wear-commute')

    expect(preset?.id).toBe('wear')
    expect(preset?.name).toBe('穿搭 · 通勤穿搭')
    expect(preset?.placeholder).toBe('说说通勤场景、公司着装要求和天气')
    expect(preset?.suggestions).toContain('通勤一周穿搭计划')
  })

  it('ignores sub skill that does not belong to the level-1 category', () => {
    const preset = resolveChatSkillPreset(SKILLS, 'wear', 'food-home')

    expect(preset?.name).toBe('穿搭')
    expect(preset?.placeholder).toContain('场合')
  })
})

const GREETING = {
  title: '文献问答',
  subtitle: '基于语料库',
  steps: [{ title: '选学科', hint: '18 个学科', prompt: '我要查内科学' }],
  capabilities: [{ label: '语料检索', description: '中日文语料' }],
} as const

describe('resolveChatSkillPreset greeting', () => {
  it('passes through the level-1 greeting', () => {
    const skills: readonly ChatSkill[] = [{ ...SKILLS[0], greeting: GREETING }, SKILLS[1]]

    expect(resolveChatSkillPreset(skills, 'wear', null)?.greeting).toEqual(GREETING)
  })

  it('sub-skill greeting overrides the level-1 greeting', () => {
    const subGreeting = { ...GREETING, title: '文献翻译' }
    const skills: readonly ChatSkill[] = [
      {
        ...SKILLS[0],
        greeting: GREETING,
        subSkills: [{ ...SKILLS[0].subSkills[0], greeting: subGreeting }],
      },
      SKILLS[1],
    ]

    expect(resolveChatSkillPreset(skills, 'wear', 'wear-commute')?.greeting).toEqual(subGreeting)
  })

  it('keeps the level-1 greeting when the sub skill declares none', () => {
    const skills: readonly ChatSkill[] = [{ ...SKILLS[0], greeting: GREETING }, SKILLS[1]]

    expect(resolveChatSkillPreset(skills, 'wear', 'wear-commute')?.greeting).toEqual(GREETING)
  })
})

describe('filterVisibleChatSkills', () => {
  it('keeps only the literature skill during the staged rollout', () => {
    const skills: readonly ChatSkill[] = [
      ...SKILLS,
      {
        id: 'literature',
        shortLabel: '文献',
        name: '文献解答',
        description: '基于医学文献库的临床问答。',
        placeholder: '提出临床问题',
        suggestions: [],
        subSkills: [],
      },
    ]

    expect(filterVisibleChatSkills(skills).map((skill) => skill.id)).toEqual(['literature'])
  })
})
