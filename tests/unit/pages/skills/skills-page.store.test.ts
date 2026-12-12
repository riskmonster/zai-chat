import { describe, expect, it } from 'vitest'

import { createSkillsPageStore } from '@/pages/skills/store/skills-page.store'

describe('skillsPageStore', () => {
  it('updates query and collapses the expanded card', () => {
    const store = createSkillsPageStore()

    store.getState().toggleSkillCard('wear')
    expect(store.getState().expandedSkillId).toBe('wear')

    store.getState().updateQuery('穿搭')
    expect(store.getState().query).toBe('穿搭')
    expect(store.getState().expandedSkillId).toBeNull()
  })

  it('toggles and collapses the expanded card', () => {
    const store = createSkillsPageStore()

    store.getState().toggleSkillCard('wear')
    store.getState().toggleSkillCard('wear')
    expect(store.getState().expandedSkillId).toBeNull()

    store.getState().toggleSkillCard('wear')
    store.getState().collapseSkillCards()
    expect(store.getState().expandedSkillId).toBeNull()
  })
})
