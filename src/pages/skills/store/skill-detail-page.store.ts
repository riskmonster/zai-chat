import { createStore, type StoreApi } from 'zustand'

interface SkillDetailPageState {
  selectedSubSkillId: string | null
  selectSubSkill: (subSkillId: string) => void
}

export function createSkillDetailPageStore(): StoreApi<SkillDetailPageState> {
  return createStore<SkillDetailPageState>()((set) => ({
    selectedSubSkillId: null,
    selectSubSkill: (subSkillId) => {
      set({ selectedSubSkillId: subSkillId })
    },
  }))
}
