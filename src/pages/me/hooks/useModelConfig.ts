import { useCallback, useState } from 'react'
import { useStore } from 'zustand'

import { AppError, toAppError } from '@/shared/lib/errors'

import {
  draftFromConfig,
  emptyModelConfigDraft,
  findProvider,
  isDraftComplete,
  type ModelConfigDraft,
  type ModelConfigState,
  type VerifyResult,
} from '../models/model-config.model'
import { modelConfigService } from '../services/model-config.service'
import type { ModelConfigService } from '../services/model-config.service'
import { createModelConfigStore } from '../store/model-config.store'

interface ModelConfigActions {
  load: () => Promise<void>
  save: () => Promise<boolean>
  verify: () => Promise<VerifyResult | null>
  remove: () => Promise<boolean>
  selectProvider: (providerId: string) => void
  updateDraft: (patch: Partial<ModelConfigDraft>) => void
}

export interface ModelConfigHookResult {
  state: ModelConfigState
  actions: ModelConfigActions
}

export function useModelConfig({
  service = modelConfigService,
}: {
  service?: ModelConfigService
} = {}): ModelConfigHookResult {
  const [store] = useState(() => createModelConfigStore())
  const state = useStore(store)

  const patchStore = useCallback(
    (patch: Partial<ModelConfigState>) => {
      store.getState().patch(patch)
    },
    [store],
  )

  const load = useCallback(async () => {
    if (store.getState().phase === 'loading') {
      return
    }
    patchStore({ phase: 'loading', error: null })
    try {
      const [providers, config] = await Promise.all([service.listProviders(), service.getConfig()])
      patchStore({
        providers,
        config,
        draft: draftFromConfig(config),
        phase: 'ready',
        error: null,
      })
    } catch (error) {
      patchStore({ phase: 'error', error: toAppError(error, 'REQUEST_FAILED') })
    }
  }, [service, store, patchStore])

  const save = useCallback(async () => {
    const { draft, providers } = store.getState()
    if (!isDraftComplete(draft, findProvider(providers, draft.provider))) {
      patchStore({
        error: new AppError({
          code: 'MODEL_CONFIG_INCOMPLETE',
          message: '璇峰畬鏁村～鍐欎緵搴斿晢銆佹ā鍨嬪拰蹇呰鐨勬湇鍔″湴鍧€',
        }),
      })
      return false
    }
    try {
      const config = await service.saveConfig(draft)
      patchStore({
        config,
        draft: { ...draft, apiKey: '' },
        error: null,
      })
      return true
    } catch (error) {
      patchStore({ error: toAppError(error, 'REQUEST_FAILED') })
      return false
    }
  }, [service, store, patchStore])

  const verify = useCallback(async () => {
    if (store.getState().config === null) {
      return null
    }
    try {
      const result = await service.verifyConfig()
      if (!result.ok) {
        patchStore({
          error: new AppError({
            code: result.code ?? 'MODEL_VERIFY_FAILED',
            message: '楠岃瘉澶辫触锛岃妫€鏌ュ瘑閽ュ拰鏈嶅姟鍦板潃',
          }),
        })
      }
      return result
    } catch (error) {
      patchStore({ error: toAppError(error, 'REQUEST_FAILED') })
      return null
    }
  }, [service, store, patchStore])

  const remove = useCallback(async () => {
    try {
      await service.removeConfig()
      patchStore({
        config: null,
        draft: emptyModelConfigDraft,
        error: null,
      })
      return true
    } catch (error) {
      patchStore({ error: toAppError(error, 'REQUEST_FAILED') })
      return false
    }
  }, [service, patchStore])

  return {
    state,
    actions: {
      load,
      save,
      verify,
      remove,
      selectProvider: (providerId) => {
        store.getState().selectProvider(providerId)
      },
      updateDraft: (patch) => {
        store.getState().updateDraft(patch)
      },
    },
  }
}
