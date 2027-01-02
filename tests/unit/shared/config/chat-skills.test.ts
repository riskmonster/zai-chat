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
    guide: {
      title: '穿搭助手',
      description: '描述场景与风格，获取搭配建议',
      steps: [{ title: '选择场景' }, { title: '描述需求' }],
      ctaLabel: '开始搭配',
    },
    subSkills: [
      {
        id: 'wear-commute',
        name: '通勤穿搭',
        description: '写字楼、通勤路上与差旅场合的得体搭配。',
        placeholder: '说说通勤场景、公司着装要求和天气',
        suggestions: ['通勤一周穿搭计划'],
        guide: {
          title: '通勤穿搭助手',
          steps: [{ title: '说明场景' }],
        },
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
    expect(preset?.guide?.title).toBe('通勤穿搭助手')
  })

  it('falls back to level-1 guide when sub skill has none', () => {
    const wear = SKILLS.find((skill) => skill.id === 'wear')
    expect(wear).toBeDefined()
    if (wear === undefined) {
      return
    }
    const skills: readonly ChatSkill[] = [
      {
        ...wear,
        subSkills: [
          {
            id: 'wear-date',
            name: '约会穿搭',
            description: '约会场景搭配。',
            suggestions: [],
          },
        ],
      },
    ]
    const preset = resolveChatSkillPreset(skills, 'wear', 'wear-date')

    expect(preset?.guide?.title).toBe('穿搭助手')
  })

  it('ignores sub skill that does not belong to the level-1 category', () => {
    const preset = resolveChatSkillPreset(SKILLS, 'wear', 'food-home')

    expect(preset?.name).toBe('穿搭')
    expect(preset?.placeholder).toContain('场合')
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
