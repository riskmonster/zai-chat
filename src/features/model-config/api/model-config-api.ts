import {
  llmProvidersUsingGet,
  meModelConfigUsingDelete,
  meModelConfigUsingGet,
  meModelConfigUsingPut,
  meModelConfigVerifyUsingPost,
} from '@/generated/openapi'

import type {
  ModelConfigDraft,
  ModelConfigView,
  ModelProviderInfo,
  VerifyResult,
} from '../model/model-config-types'
import { toModelConfigView, toModelProviderInfo } from './model-config-mapper'

export interface ModelConfigApi {
  listProviders(): Promise<ModelProviderInfo[]>
  getConfig(): Promise<ModelConfigView | null>
  saveConfig(draft: ModelConfigDraft): Promise<ModelConfigView>
  removeConfig(): Promise<void>
  verifyConfig(): Promise<VerifyResult>
}

export const modelConfigApi: ModelConfigApi = {
  async listProviders() {
    const page = await llmProvidersUsingGet({})
    return page.items.map(toModelProviderInfo)
  },
  async getConfig() {
    const config = await meModelConfigUsingGet({})
    return config === null ? null : toModelConfigView(config)
  },
  async saveConfig(draft) {
    if (draft.provider === null) {
      throw new Error('provider is required')
    }
    const config = await meModelConfigUsingPut({
      body: {
        provider: draft.provider,
        model: draft.model.trim(),
        apiBase: draft.apiBase.trim().length > 0 ? draft.apiBase.trim() : null,
        ...(draft.apiKey.trim().length > 0 ? { apiKey: draft.apiKey.trim() } : {}),
      },
    })
    if (config === null) {
      throw new Error('model config save returned empty data')
    }
    return toModelConfigView(config)
  },
  async removeConfig() {
    await meModelConfigUsingDelete({})
  },
  async verifyConfig() {
    const result = await meModelConfigVerifyUsingPost({})
    return {
      ok: result.ok,
      code: result.code ?? null,
    }
  },
}
