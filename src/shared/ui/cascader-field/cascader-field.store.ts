import { createStore, type StoreApi } from 'zustand'

interface CascaderFieldState {
  isOpen: boolean
  /** 弹层内的临时选中路径；关闭时丢弃，提交时写入受控 value */
  draftPath: string[]
  open: (path: string[]) => void
  setDraftPath: (path: string[]) => void
  close: () => void
}

export function createCascaderFieldStore(): StoreApi<CascaderFieldState> {
  return createStore<CascaderFieldState>()((set) => ({
    isOpen: false,
    draftPath: [],
    open: (path) => {
      set({ isOpen: true, draftPath: [...path] })
    },
    setDraftPath: (path) => {
      set({ draftPath: [...path] })
    },
    close: () => {
      set({ isOpen: false })
    },
  }))
}
