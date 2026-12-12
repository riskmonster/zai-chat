import { AppError, toAppError } from '@/shared/lib/errors'

import { modelConfigApi, type ModelConfigApi } from '../api/model-config-api'
import { findProvider, isDraftComplete, type VerifyResult } from '../model/model-config-types'
import {
  draftFromConfig,
  useModelConfigStore,
  type ModelConfigState,
} from '../store/model-config-store'

export interface ModelConfigController {
  load(): Promise<void>
  save(): Promise<boolean>
  verify(): Promise<VerifyResult | null>
  remove(): Promise<boolean>
}

type ModelConfigStoreApi = Pick<typeof useModelConfigStore, 'getState'>

export function createModelConfigController({
  api = modelConfigApi,
  store = useModelConfigStore,
}: {
  api?: ModelConfigApi
  store?: ModelConfigStoreApi
} = {}): ModelConfigController {
  const patchStore = (patch: Partial<ModelConfigState>) => {
    store.getState().patch(patch)
  }

  const controller: ModelConfigController = {
    async load() {
      if (store.getState().phase === 'loading') {
        return
      }
      patchStore({ phase: 'loading', error: null })
      try {
        const [providers, config] = await Promise.all([api.listProviders(), api.getConfig()])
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
    },

    async save() {
      const { draft, providers } = store.getState()
      if (!isDraftComplete(draft, findProvider(providers, draft.provider))) {
        patchStore({
          error: new AppError({
            code: 'MODEL_CONFIG_INCOMPLETE',
            message: '请完整填写供应商、模型和必要的服务地址',
          }),
        })
        return false
      }
      try {
        const config = await api.saveConfig(draft)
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
    },

    async verify() {
      if (store.getState().config === null) {
        return null
      }
      try {
        const result = await api.verifyConfig()
        if (!result.ok) {
          patchStore({
            error: new AppError({
              code: result.code ?? 'MODEL_VERIFY_FAILED',
              message: '验证失败，请检查密钥和服务地址',
            }),
          })
        }
        return result
      } catch (error) {
        patchStore({ error: toAppError(error, 'REQUEST_FAILED') })
        return null
      }
    },

    async remove() {
      try {
        await api.removeConfig()
        patchStore({
          config: null,
          draft: { provider: null, model: '', apiBase: '', apiKey: '' },
          error: null,
        })
        return true
      } catch (error) {
        patchStore({ error: toAppError(error, 'REQUEST_FAILED') })
        return false
      }
    },
  }

  return controller
}

export const modelConfigController = createModelConfigController()
