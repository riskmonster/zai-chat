import { createStore, type StoreApi } from 'zustand'

interface MePageState {
  isLogoutDialogOpen: boolean
  isLoggingOut: boolean
  setIsLogoutDialogOpen: (open: boolean) => void
  setIsLoggingOut: (loggingOut: boolean) => void
}

export function createMePageStore(): StoreApi<MePageState> {
  return createStore<MePageState>()((set) => ({
    isLogoutDialogOpen: false,
    isLoggingOut: false,
    setIsLogoutDialogOpen: (isLogoutDialogOpen) => {
      set({ isLogoutDialogOpen })
    },
    setIsLoggingOut: (isLoggingOut) => {
      set({ isLoggingOut })
    },
  }))
}
