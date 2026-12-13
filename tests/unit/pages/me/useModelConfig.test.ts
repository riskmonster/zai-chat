import { act, renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useModelConfig } from '@/pages/me/hooks/useModelConfig'
import type { ModelConfigService } from '@/pages/me/services/model-config.service'
import type { ModelConfigView, ModelProviderInfo } from '@/pages/me/models/model-config.model'

vi.mock('@/pages/me/services/model-config.service', () => ({
  modelConfigService: {},
}))

const providers: ModelProviderInfo[] = [
  {
    provider: 'deepseek',
    name: 'DeepSeek',
    defaultBaseUrl: 'https://api.deepseek.com/v1',
    defaultModel: 'deepseek-chat',
    requiresBaseUrl: false,
    managedKeyAvailable: true,
    docsUrl: 'https://api-docs.deepseek.com',
  },
  {
    provider: 'fastgpt',
    name: 'FastGPT',
    defaultBaseUrl: null,
    defaultModel: null,
    requiresBaseUrl: true,
    managedKeyAvailable: false,
    docsUrl: 'https://doc.fastgpt.io',
  },
]

const savedConfig: ModelConfigView = {
  provider: 'deepseek',
  model: 'deepseek-chat',
  apiBase: null,
  keyHint: '1234',
  keySource: 'user',
  hasApiKey: true,
  isEnabled: true,
}

function createService(overrides: Partial<ModelConfigService> = {}): ModelConfigService {
  return {
    listProviders: vi.fn().mockResolvedValue(providers),
    getConfig: vi.fn().mockResolvedValue(null),
    saveConfig: vi.fn().mockResolvedValue(savedConfig),
    removeConfig: vi.fn().mockResolvedValue(undefined),
    verifyConfig: vi.fn().mockResolvedValue({ ok: true, code: null }),
    ...overrides,
  }
}

function renderModelConfig(overrides: Partial<ModelConfigService> = {}) {
  const service = createService(overrides)
  const view = renderHook(() => useModelConfig({ service }))
  return { service, ...view }
}

describe('useModelConfig', () => {
  it('loads providers and applies provider defaults on selection', async () => {
    const { result } = renderModelConfig()
    await act(async () => {
      await result.current.actions.load()
    })

    expect(result.current.state.phase).toBe('ready')
    expect(result.current.state.providers).toHaveLength(2)

    act(() => {
      result.current.actions.selectProvider('deepseek')
    })
    expect(result.current.state.draft.provider).toBe('deepseek')
    expect(result.current.state.draft.model).toBe('deepseek-chat')
    expect(result.current.state.draft.apiBase).toBe('https://api.deepseek.com/v1')
  })

  it('requires base url and api key flow through save', async () => {
    const saveConfig = vi.fn().mockResolvedValue(savedConfig)
    const { result } = renderModelConfig({ saveConfig })
    await act(async () => {
      await result.current.actions.load()
    })

    act(() => {
      result.current.actions.selectProvider('fastgpt')
      result.current.actions.updateDraft({ model: 'app', apiKey: 'sk-test-1234' })
    })
    let didSave = false
    await act(async () => {
      didSave = await result.current.actions.save()
    })
    expect(didSave).toBe(false)
    expect(result.current.state.error?.code).toBe('MODEL_CONFIG_INCOMPLETE')

    act(() => {
      result.current.actions.updateDraft({ apiBase: 'https://fastgpt.example.com' })
    })
    await act(async () => {
      didSave = await result.current.actions.save()
    })
    expect(didSave).toBe(true)
    expect(saveConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        provider: 'fastgpt',
        apiBase: 'https://fastgpt.example.com',
        apiKey: 'sk-test-1234',
      }),
    )
    expect(result.current.state.draft.apiKey).toBe('')
    expect(result.current.state.config?.keyHint).toBe('1234')
  })

  it('keeps stored key when api key is left empty', async () => {
    const saveConfig = vi.fn().mockResolvedValue(savedConfig)
    const { result } = renderModelConfig({
      getConfig: vi.fn().mockResolvedValue(savedConfig),
      saveConfig,
    })
    await act(async () => {
      await result.current.actions.load()
    })

    expect(result.current.state.draft.apiKey).toBe('')
    act(() => {
      result.current.actions.updateDraft({ model: 'deepseek-reasoner' })
    })
    let didSave = false
    await act(async () => {
      didSave = await result.current.actions.save()
    })
    expect(didSave).toBe(true)
    expect(saveConfig).toHaveBeenCalledWith(expect.objectContaining({ apiKey: '' }))
  })

  it('verifies and removes the stored config', async () => {
    const { result } = renderModelConfig({
      getConfig: vi.fn().mockResolvedValue(savedConfig),
      verifyConfig: vi.fn().mockResolvedValue({ ok: false, code: 'MODEL_AUTH_FAILED' }),
    })
    await act(async () => {
      await result.current.actions.load()
    })

    let verifyResult: { ok: boolean; code: string | null } | null = null
    await act(async () => {
      verifyResult = await result.current.actions.verify()
    })
    expect(verifyResult).toEqual({ ok: false, code: 'MODEL_AUTH_FAILED' })
    expect(result.current.state.error?.code).toBe('MODEL_AUTH_FAILED')

    let didRemove = false
    await act(async () => {
      didRemove = await result.current.actions.remove()
    })
    await waitFor(() => {
      expect(didRemove).toBe(true)
    })
    expect(result.current.state.config).toBeNull()
    expect(result.current.state.draft.provider).toBeNull()
  })
})
