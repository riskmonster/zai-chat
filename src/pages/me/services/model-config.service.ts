import { modelConfigApi as transport } from '@/shared/api/model-config'

import type {
  ModelConfigDraft,
  ModelConfigView,
  ModelProviderInfo,
  VerifyResult,
} from '../models/model-config.model'

type ProviderListDto = Awaited<ReturnType<typeof transport.listProviders>>
type ProviderDto = ProviderListDto['items'][number]
type ConfigDto = NonNullable<Awaited<ReturnType<typeof transport.getConfig>>>
type SaveConfigBody = Parameters<typeof transport.saveConfig>[0]

function toModelProviderInfo(dto: ProviderDto): ModelProviderInfo {
  return {
    provider: dto.provider,
    name: dto.name,
    defaultBaseUrl: dto.defaultBaseUrl ?? null,
    defaultModel: dto.defaultModel ?? null,
    requiresBaseUrl: dto.requiresBaseUrl,
    managedKeyAvailable: dto.managedKeyAvailable,
    docsUrl: dto.docsUrl,
  }
}

function toModelConfigView(dto: ConfigDto): ModelConfigView {
  return {
    provider: dto.provider,
    model: dto.model,
    apiBase: dto.apiBase ?? null,
    keyHint: dto.keyHint,
    keySource: dto.keySource,
    hasApiKey: dto.hasApiKey,
    isEnabled: dto.isEnabled,
  }
}

/**
 * 模型配置薄路由层：只做 transport 调用与 DTO→领域映射，不感知 store 与 UI。
 */
export const modelConfigService = {
  async listProviders(): Promise<ModelProviderInfo[]> {
    const page = await transport.listProviders()
    return page.items.map(toModelProviderInfo)
  },
  async getConfig(): Promise<ModelConfigView | null> {
    const config = await transport.getConfig()
    return config === null ? null : toModelConfigView(config)
  },
  async saveConfig(draft: ModelConfigDraft): Promise<ModelConfigView> {
    if (draft.provider === null) {
      throw new Error('provider is required')
    }
    const body: SaveConfigBody = {
      provider: draft.provider,
      model: draft.model.trim(),
      apiBase: draft.apiBase.trim().length > 0 ? draft.apiBase.trim() : null,
    }
    if (draft.useManagedKey) {
      body.useManagedKey = true
    } else if (draft.apiKey.trim().length > 0) {
      body.apiKey = draft.apiKey.trim()
    }
    const config = await transport.saveConfig(body)
    if (config === null) {
      throw new Error('model config save returned empty data')
    }
    return toModelConfigView(config)
  },
  async removeConfig(): Promise<void> {
    await transport.removeConfig()
  },
  async verifyConfig(): Promise<VerifyResult> {
    const result = await transport.verifyConfig()
    return {
      ok: result.ok,
      code: result.code ?? null,
    }
  },
}

export type ModelConfigService = typeof modelConfigService
