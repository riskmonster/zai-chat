import { AppError, toAppError } from '@/shared/lib/errors'

import { modelConfigApi, type ModelConfigApi } from '../api/model-config-api'
import {
  findProvider,
  isDraftComplete,
  resolveProviderDefaults,
  type ModelConfigDraft,
  type ModelConfigView,
  type ModelProviderInfo,
  type VerifyResult,
} from '../model/model-config-types'

export type ModelConfigLoadPhase = 'idle' | 'loading' | 'ready' | 'error'

export interface ModelConfigState {
  phase: ModelConfigLoadPhase
  providers: ModelProviderInfo[]
  config: ModelConfigView | null
  draft: ModelConfigDraft
  error: AppError | null
}

export interface ModelConfigController {
  getState(): ModelConfigState
  subscribe(listener: () => void): () => void
  load(): Promise<void>
  selectProvider(providerId: string): void
  updateDraft(patch: Partial<ModelConfigDraft>): void
  save(): Promise<boolean>
  verify(): Promise<VerifyResult | null>
  remove(): Promise<boolean>
  resetDraftFromConfig(): void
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

function draftFromConfig(config: ModelConfigView | null): ModelConfigDraft {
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

export function createModelConfigController({
  api = modelConfigApi,
}: {
  api?: ModelConfigApi
} = {}): ModelConfigController {
  let state = initialState
  const listeners = new Set<() => void>()

  const emit = () => {
    for (const listener of listeners) {
      listener()
    }
  }

  const setState = (patch: Partial<ModelConfigState>) => {
    state = { ...state, ...patch }
    emit()
  }

  const getProvider = () => findProvider(state.providers, state.draft.provider)

  const controller: ModelConfigController = {
    getState: () => state,

    subscribe(listener) {
      listeners.add(listener)
      return () => {
        listeners.delete(listener)
      }
    },

    async load() {
      if (state.phase === 'loading') {
        return
      }
      setState({ phase: 'loading', error: null })
      try {
        const [providers, config] = await Promise.all([api.listProviders(), api.getConfig()])
        state = {
          ...state,
          providers,
          config,
          draft: draftFromConfig(config),
          phase: 'ready',
          error: null,
        }
        emit()
      } catch (error) {
        setState({ phase: 'error', error: toAppError(error, 'REQUEST_FAILED') })
      }
    },

    selectProvider(providerId) {
      const provider = findProvider(state.providers, providerId)
      const defaults = resolveProviderDefaults(provider)
      const isKeepingExisting = state.config?.provider === providerId
      setState({
        draft: {
          ...state.draft,
          provider: providerId,
          model: isKeepingExisting ? state.draft.model : defaults.model,
          apiBase:
            isKeepingExisting &&
            state.config?.apiBase !== null &&
            state.config?.apiBase !== undefined
              ? state.draft.apiBase
              : defaults.apiBase,
        },
      })
    },

    updateDraft(patch) {
      setState({ draft: { ...state.draft, ...patch } })
    },

    async save() {
      const provider = getProvider()
      if (!isDraftComplete(state.draft, provider)) {
        setState({
          error: new AppError({
            code: 'MODEL_CONFIG_INCOMPLETE',
            message: '请完整填写供应商、模型和必要的服务地址',
          }),
        })
        return false
      }
      try {
        const config = await api.saveConfig(state.draft)
        setState({
          config,
          draft: { ...state.draft, apiKey: '' },
          error: null,
        })
        return true
      } catch (error) {
        setState({ error: toAppError(error, 'REQUEST_FAILED') })
        return false
      }
    },

    async verify() {
      if (state.config === null) {
        return null
      }
      try {
        const result = await api.verifyConfig()
        if (!result.ok) {
          setState({
            error: new AppError({
              code: result.code ?? 'MODEL_VERIFY_FAILED',
              message: '验证失败，请检查密钥和服务地址',
            }),
          })
        }
        return result
      } catch (error) {
        setState({ error: toAppError(error, 'REQUEST_FAILED') })
        return null
      }
    },

    async remove() {
      try {
        await api.removeConfig()
        setState({
          config: null,
          draft: emptyDraft,
          error: null,
        })
        return true
      } catch (error) {
        setState({ error: toAppError(error, 'REQUEST_FAILED') })
        return false
      }
    },

    resetDraftFromConfig() {
      setState({ draft: draftFromConfig(state.config), error: null })
    },
  }

  return controller
}

export const modelConfigController = createModelConfigController()
