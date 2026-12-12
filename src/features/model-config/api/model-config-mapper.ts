import type {
  LlmProvider as LlmProviderDto,
  ModelConfig as ModelConfigDto,
} from '@/generated/openapi/types'

import type { ModelConfigView, ModelProviderInfo } from '../model/model-config-types'

export function toModelProviderInfo(dto: LlmProviderDto): ModelProviderInfo {
  return {
    provider: dto.provider,
    name: dto.name,
    defaultBaseUrl: dto.defaultBaseUrl ?? null,
    defaultModel: dto.defaultModel ?? null,
    requiresBaseUrl: dto.requiresBaseUrl,
    docsUrl: dto.docsUrl,
  }
}

export function toModelConfigView(dto: ModelConfigDto): ModelConfigView {
  return {
    provider: dto.provider,
    model: dto.model,
    apiBase: dto.apiBase ?? null,
    keyHint: dto.keyHint,
    hasApiKey: dto.hasApiKey,
    isEnabled: dto.isEnabled,
  }
}
