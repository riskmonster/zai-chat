import { createStore, type StoreApi } from 'zustand'

interface SkillsPageState {
  query: string
  expandedSkillId: string | null
  updateQuery: (query: string) => void
  toggleSkillCard: (skillId: string) => void
  collapseSkillCards: () => void
}

export function createSkillsPageStore(): StoreApi<SkillsPageState> {
  return createStore<SkillsPageState>()((set, get) => ({
    query: '',
    expandedSkillId: null,
    updateQuery: (query) => {
      set({ query, expandedSkillId: null })
    },
    toggleSkillCard: (skillId) => {
      set({ expandedSkillId: get().expandedSkillId === skillId ? null : skillId })
    },
    collapseSkillCards: () => {
      set({ expandedSkillId: null })
    },
  }))
}
