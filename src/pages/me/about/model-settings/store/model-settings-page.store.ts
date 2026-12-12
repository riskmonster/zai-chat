import { createStore, type StoreApi } from 'zustand'

import type { ModelSettingsBusyAction } from '../models/model-settings-page.model'

interface ModelSettingsPageState {
  busyAction: ModelSettingsBusyAction | null
  isProviderSheetOpen: boolean
  isVerified: boolean
  setBusyAction: (action: ModelSettingsBusyAction | null) => void
  setIsProviderSheetOpen: (open: boolean) => void
  setIsVerified: (verified: boolean) => void
}

export function createModelSettingsPageStore(): StoreApi<ModelSettingsPageState> {
  return createStore<ModelSettingsPageState>()((set) => ({
    busyAction: null,
    isProviderSheetOpen: false,
    isVerified: false,
    setBusyAction: (busyAction) => {
      set({ busyAction })
    },
    setIsProviderSheetOpen: (isProviderSheetOpen) => {
      set({ isProviderSheetOpen })
    },
    setIsVerified: (isVerified) => {
      set({ isVerified })
    },
  }))
}
