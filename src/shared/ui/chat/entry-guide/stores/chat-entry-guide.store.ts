import { createStore, type StoreApi } from 'zustand'

interface ChatEntryGuideState {
  /** discipline name → 展开态；默认全部收起，控制大目录的渲染量 */
  expandedDisciplines: Record<string, boolean>
  toggleDiscipline: (name: string) => void
}

export function createChatEntryGuideStore(): StoreApi<ChatEntryGuideState> {
  return createStore<ChatEntryGuideState>()((set) => ({
    expandedDisciplines: {},
    toggleDiscipline: (name) => {
      set((state) => ({
        expandedDisciplines: {
          ...state.expandedDisciplines,
          [name]: state.expandedDisciplines[name] !== true,
        },
      }))
    },
  }))
}
