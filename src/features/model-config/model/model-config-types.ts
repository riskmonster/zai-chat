export interface ModelProviderInfo {
  provider: string
  name: string
  defaultBaseUrl: string | null
  defaultModel: string | null
  requiresBaseUrl: boolean
  docsUrl: string
}

export interface ModelConfigView {
  provider: string
  model: string
  apiBase: string | null
  keyHint: string
  hasApiKey: boolean
  isEnabled: boolean
}

export interface ModelConfigDraft {
  provider: string | null
  model: string
  apiBase: string
  apiKey: string
}

export interface VerifyResult {
  ok: boolean
  code: string | null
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
