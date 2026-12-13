import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { SkillList } from '@/generated/openapi/types'
import { useSkillCatalogStore } from '@/shared/skills/skill-catalog.store'

const { listSkillsMock } = vi.hoisted(() => ({
  listSkillsMock: vi.fn(),
}))

vi.mock('@/shared/api/skills', () => ({
  skillsApi: { listSkills: listSkillsMock },
}))

const CATALOG: SkillList = {
  items: [
    {
      id: 'wear',
      name: '穿搭',
      description: '按场合、天气和风格，给你能直接照着穿的搭配方案。',
      shortLabel: '穿',
      placeholder: '描述场合、天气，或上传想搭配的单品',
      suggestions: ['今天通勤怎么穿'],
      paramsSchema: {},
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
  ],
}

describe('skill catalog store', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useSkillCatalogStore.setState({ status: 'idle', skills: [] })
  })

  it('loads and maps the backend catalog once', async () => {
    listSkillsMock.mockResolvedValue(CATALOG)

    await useSkillCatalogStore.getState().load()

    const state = useSkillCatalogStore.getState()
    expect(state.status).toBe('ready')
    expect(state.skills).toHaveLength(1)
    expect(state.skills[0]?.id).toBe('wear')
    expect(state.skills[0]?.subSkills[0]?.id).toBe('wear-commute')
    expect(listSkillsMock).toHaveBeenCalledTimes(1)

    await useSkillCatalogStore.getState().load()
    expect(listSkillsMock).toHaveBeenCalledTimes(1)
  })

  it('transitions to error and retries on next load', async () => {
    listSkillsMock.mockRejectedValueOnce(new Error('network'))
    listSkillsMock.mockResolvedValueOnce(CATALOG)

    await useSkillCatalogStore.getState().load()
    expect(useSkillCatalogStore.getState().status).toBe('error')

    await useSkillCatalogStore.getState().load()
    expect(useSkillCatalogStore.getState().status).toBe('ready')
    expect(listSkillsMock).toHaveBeenCalledTimes(2)
  })
})
