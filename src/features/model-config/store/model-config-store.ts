import { create, type StoreApi, type UseBoundStore } from 'zustand'

import type { AppError } from '@/shared/lib/errors'

import {
  findProvider,
  resolveProviderDefaults,
  type ModelConfigDraft,
  type ModelConfigView,
  type ModelProviderInfo,
} from '../model/model-config-types'

export type ModelConfigLoadPhase = 'idle' | 'loading' | 'ready' | 'error'

export interface ModelConfigState {
  phase: ModelConfigLoadPhase
  providers: ModelProviderInfo[]
  config: ModelConfigView | null
  draft: ModelConfigDraft
  error: AppError | null
}

interface ModelConfigStoreState extends ModelConfigState {
  patch: (patch: Partial<ModelConfigState>) => void
  selectProvider: (providerId: string) => void
  updateDraft: (patch: Partial<ModelConfigDraft>) => void
}

const emptyDraft: ModelConfigDraft = {
  provider: null,
  model: '',
  apiBase: '',
  apiKey: '',
}

const initialState: ModelConfigState = {
  phase: 'idle',
  providers: [],
  config: null,
  draft: emptyDraft,
  error: null,
}

export function draftFromConfig(config: ModelConfigView | null): ModelConfigDraft {
  if (config === null) {
    return emptyDraft
  }
  return {
    provider: config.provider,
    model: config.model,
    apiBase: config.apiBase ?? '',
    apiKey: '',
  }
}

export function createModelConfigStore(): UseBoundStore<StoreApi<ModelConfigStoreState>> {
  return create<ModelConfigStoreState>()((set, get) => ({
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
      set({
        draft: {
          ...draft,
          provider: providerId,
          model: isKeepingExisting ? draft.model : defaults.model,
          apiBase: isKeepingApiBase ? draft.apiBase : defaults.apiBase,
        },
      })
    },

    updateDraft: (patch) => {
      set((state) => ({ draft: { ...state.draft, ...patch } }))
    },
  }))
}

export const useModelConfigStore = createModelConfigStore()
