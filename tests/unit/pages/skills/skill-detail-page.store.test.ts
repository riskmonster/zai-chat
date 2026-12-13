import { describe, expect, it } from 'vitest'

import { createSkillDetailPageStore } from '@/pages/skills/store/skill-detail-page.store'

describe('skillDetailPageStore', () => {
  it('opens and closes the sub picker', () => {
    const store = createSkillDetailPageStore()

    expect(store.getState().isSubPickerOpen).toBe(false)

    store.getState().openSubPicker()
    expect(store.getState().isSubPickerOpen).toBe(true)

    store.getState().closeSubPicker()
    expect(store.getState().isSubPickerOpen).toBe(false)
  })

  it('selects a sub skill and closes the picker', () => {
    const store = createSkillDetailPageStore()

    store.getState().openSubPicker()
    store.getState().selectSubSkill('wear-commute')

    expect(store.getState().selectedSubSkillId).toBe('wear-commute')
    expect(store.getState().isSubPickerOpen).toBe(false)
  })
})
