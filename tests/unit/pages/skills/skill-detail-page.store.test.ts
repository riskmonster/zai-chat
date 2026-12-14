import { describe, expect, it } from 'vitest'

import { createSkillDetailPageStore } from '@/pages/skills/store/skill-detail-page.store'

describe('skillDetailPageStore', () => {
  it('selects and re-selects a sub skill', () => {
    const store = createSkillDetailPageStore()

    expect(store.getState().selectedSubSkillId).toBeNull()

    store.getState().selectSubSkill('wear-commute')
    expect(store.getState().selectedSubSkillId).toBe('wear-commute')

    store.getState().selectSubSkill('wear-casual')
    expect(store.getState().selectedSubSkillId).toBe('wear-casual')
  })
})
