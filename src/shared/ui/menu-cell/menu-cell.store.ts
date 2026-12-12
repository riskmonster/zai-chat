import { createStore, type StoreApi } from 'zustand'

interface MenuCellState {
  isInnerOpen: boolean
  setIsInnerOpen: (open: boolean) => void
}

export function createMenuCellStore(): StoreApi<MenuCellState> {
  return createStore<MenuCellState>()((set) => ({
    isInnerOpen: false,
    setIsInnerOpen: (isInnerOpen) => {
      set({ isInnerOpen })
    },
  }))
}
