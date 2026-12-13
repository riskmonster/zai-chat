import { createStore, type StoreApi } from 'zustand'

import {
  emptyModelConfigDraft,
  findProvider,
  resolveProviderDefaults,
  type ModelConfigDraft,
  type ModelConfigState,
} from '../models/model-config.model'

interface ModelConfigStoreState extends ModelConfigState {
  patch: (patch: Partial<ModelConfigState>) => void
  selectProvider: (providerId: string) => void
  updateDraft: (patch: Partial<ModelConfigDraft>) => void
}

const initialState: ModelConfigState = {
  phase: 'idle',
  providers: [],
  config: null,
  draft: emptyModelConfigDraft,
  error: null,
}

export function createModelConfigStore(): StoreApi<ModelConfigStoreState> {
  return createStore<ModelConfigStoreState>()((set, get) => ({
    ...initialState,

    patch: (patch) => {
      set(patch)
    },

    selectProvider: (providerId) => {
      const { providers, config, draft } = get()
      const provider = findProvider(providers, providerId)
      const defaults = resolveProviderDefaults(provider)
      const isKeepingExisting = config?.provider === providerId
      const isKeepingApiBase = isKeepingExisting && config.apiBase !== null
      const canUseManagedKey = provider?.managedKeyAvailable === true
      set({
        draft: {
          ...draft,
          provider: providerId,
          model: isKeepingExisting ? draft.model : defaults.model,
          apiBase: isKeepingApiBase ? draft.apiBase : defaults.apiBase,
          useManagedKey: canUseManagedKey ? draft.useManagedKey : false,
        },
      })
    },

    updateDraft: (patch) => {
      set((state) => ({ draft: { ...state.draft, ...patch } }))
    },
  }))
}
