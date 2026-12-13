// me 区块私有领域模型：如需跨页共享（如 chat 详情判断是否已配置），应上移至 src/shared
import type { AppError } from '@/shared/lib/errors'

export interface ModelProviderInfo {
  provider: string
  name: string
  defaultBaseUrl: string | null
  defaultModel: string | null
  requiresBaseUrl: boolean
  managedKeyAvailable: boolean
  docsUrl: string
}

type ModelKeySource = 'user' | 'platform'

export interface ModelConfigView {
  provider: string
  model: string
  apiBase: string | null
  keyHint: string
  keySource: ModelKeySource
  hasApiKey: boolean
  isEnabled: boolean
}

export interface ModelConfigDraft {
  provider: string | null
  model: string
  apiBase: string
  apiKey: string
  useManagedKey: boolean
}

export interface VerifyResult {
  ok: boolean
  code: string | null
}

export type ModelConfigLoadPhase = 'idle' | 'loading' | 'ready' | 'error'

export interface ModelConfigState {
  phase: ModelConfigLoadPhase
  providers: ModelProviderInfo[]
  config: ModelConfigView | null
  draft: ModelConfigDraft
  error: AppError | null
}

export function findProvider(
  providers: readonly ModelProviderInfo[],
  providerId: string | null,
): ModelProviderInfo | null {
  if (providerId === null) {
    return null
  }
  return providers.find((provider) => provider.provider === providerId) ?? null
}

export function resolveProviderDefaults(provider: ModelProviderInfo | null): {
  apiBase: string
  model: string
} {
  return {
    apiBase: provider?.defaultBaseUrl ?? '',
    model: provider?.defaultModel ?? '',
  }
}

export function isDraftComplete(
  draft: ModelConfigDraft,
  provider: ModelProviderInfo | null,
): boolean {
  if (draft.provider === null || provider === null) {
    return false
  }
  if (draft.model.trim().length === 0) {
    return false
  }
  if (provider.requiresBaseUrl && draft.apiBase.trim().length === 0) {
    return false
  }
  return true
}

export const emptyModelConfigDraft: ModelConfigDraft = {
  provider: null,
  model: '',
  apiBase: '',
  apiKey: '',
  useManagedKey: false,
}

export function draftFromConfig(config: ModelConfigView | null): ModelConfigDraft {
  if (config === null) {
    return emptyModelConfigDraft
  }
  return {
    provider: config.provider,
    model: config.model,
    apiBase: config.apiBase ?? '',
    apiKey: '',
    useManagedKey: config.keySource === 'platform',
  }
}

export function isDraftDirty(draft: ModelConfigDraft, config: ModelConfigView | null): boolean {
  const baseline = draftFromConfig(config)
  return (
    draft.provider !== baseline.provider ||
    draft.model !== baseline.model ||
    draft.apiBase !== baseline.apiBase ||
    draft.apiKey.length > 0 ||
    draft.useManagedKey !== baseline.useManagedKey
  )
}
