import { act, renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { ChatSkill } from '@/shared/config/chat-skills'
import { useSkillCatalog } from '@/shared/skills/hooks/useSkillCatalog'
import { useSkillCatalogStore } from '@/shared/skills/skill-catalog.store'

const { fetchSkillCatalogMock } = vi.hoisted(() => ({
  fetchSkillCatalogMock: vi.fn(),
}))

vi.mock('@/shared/skills/skill-catalog.service', () => ({
  fetchSkillCatalog: fetchSkillCatalogMock,
}))

const SKILLS: readonly ChatSkill[] = [
  {
    id: 'literature',
    shortLabel: '文献',
    name: '文献解答',
    description: '基于医学文献库的临床问答，给出有出处、有证据等级的循证解答。',
    placeholder: '提出临床问题，说说学科与想了解的深度',
    suggestions: ['高血压一线用药怎么选'],
    subSkills: [],
  },
]

describe('useSkillCatalog', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useSkillCatalogStore.setState({ status: 'idle', skills: [] })
  })

  it('refreshes and replaces the catalog on success', async () => {
    fetchSkillCatalogMock.mockResolvedValue([
      {
        id: 'wear',
        shortLabel: '穿',
        name: '穿搭',
        description: '穿搭建议',
        placeholder: '说说穿搭需求',
        suggestions: [],
        subSkills: [],
      },
      ...SKILLS,
    ])
    const { result } = renderHook(() => useSkillCatalog())

    await act(async () => {
      await result.current.refresh()
    })

    expect(result.current.status).toBe('ready')
    expect(result.current.skills).toEqual(SKILLS)
    expect(result.current.skills.map((skill) => skill.id)).toEqual(['literature'])
    expect(fetchSkillCatalogMock).toHaveBeenCalledTimes(1)
  })

  it('keeps the previous catalog when refresh fails', async () => {
    useSkillCatalogStore.setState({ status: 'ready', skills: SKILLS })
    fetchSkillCatalogMock.mockRejectedValue(new Error('network'))
    const { result } = renderHook(() => useSkillCatalog())

    await act(async () => {
      await result.current.refresh()
    })

    expect(result.current.status).toBe('ready')
    expect(result.current.skills).toEqual(SKILLS)
  })

  it('deduplicates concurrent refresh requests', async () => {
    let resolveCatalog: (skills: readonly ChatSkill[]) => void = () => undefined
    fetchSkillCatalogMock.mockReturnValue(
      new Promise<readonly ChatSkill[]>((resolve) => {
        resolveCatalog = resolve
      }),
    )
    const { result } = renderHook(() => useSkillCatalog())

    await act(async () => {
      const first = result.current.refresh()
      const second = result.current.refresh()
      resolveCatalog(SKILLS)
      await Promise.all([first, second])
    })

    expect(fetchSkillCatalogMock).toHaveBeenCalledTimes(1)
    expect(result.current.skills).toEqual(SKILLS)
  })
})
