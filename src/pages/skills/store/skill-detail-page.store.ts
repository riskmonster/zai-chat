import { createStore, type StoreApi } from 'zustand'

interface SkillDetailPageState {
  selectedSubSkillId: string | null
  isSubPickerOpen: boolean
  selectSubSkill: (subSkillId: string) => void
  openSubPicker: () => void
  closeSubPicker: () => void
}

export function createSkillDetailPageStore(): StoreApi<SkillDetailPageState> {
  return createStore<SkillDetailPageState>()((set) => ({
    selectedSubSkillId: null,
    isSubPickerOpen: false,
    selectSubSkill: (subSkillId) => {
      set({ selectedSubSkillId: subSkillId, isSubPickerOpen: false })
    },
    openSubPicker: () => {
      set({ isSubPickerOpen: true })
    },
    closeSubPicker: () => {
      set({ isSubPickerOpen: false })
    },
  }))
}
