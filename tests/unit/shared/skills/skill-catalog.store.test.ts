import { beforeEach, describe, expect, it } from 'vitest'

import type { ChatSkill } from '@/shared/config/chat-skills'
import { useSkillCatalogStore } from '@/shared/skills/skill-catalog.store'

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

describe('skill catalog store', () => {
  beforeEach(() => {
    useSkillCatalogStore.setState({ status: 'idle', skills: [] })
  })

  it('applies a loaded catalog and transitions to ready', () => {
    useSkillCatalogStore.getState().beginRefresh()
    expect(useSkillCatalogStore.getState().status).toBe('loading')

    useSkillCatalogStore.getState().applyCatalog(SKILLS)

    const state = useSkillCatalogStore.getState()
    expect(state.status).toBe('ready')
    expect(state.skills).toEqual(SKILLS)
  })

  it('marks an initial refresh failure as error', () => {
    useSkillCatalogStore.getState().beginRefresh()
    useSkillCatalogStore.getState().markRefreshFailed()

    expect(useSkillCatalogStore.getState().status).toBe('error')
  })

  it('keeps the previous catalog visible when a refresh fails', () => {
    useSkillCatalogStore.getState().applyCatalog(SKILLS)
    useSkillCatalogStore.getState().beginRefresh()

    expect(useSkillCatalogStore.getState().status).toBe('ready')

    useSkillCatalogStore.getState().markRefreshFailed()

    const state = useSkillCatalogStore.getState()
    expect(state.status).toBe('ready')
    expect(state.skills).toEqual(SKILLS)
  })
})
