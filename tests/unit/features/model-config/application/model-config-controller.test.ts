import { describe, expect, it, vi } from 'vitest'

import type { ModelConfigApi } from '@/features/model-config/api/model-config-api'
import { createModelConfigController } from '@/features/model-config/application/model-config-controller'
import type {
  ModelConfigView,
  ModelProviderInfo,
} from '@/features/model-config/model/model-config-types'
import { createModelConfigStore } from '@/features/model-config/store/model-config-store'

vi.mock('@/features/model-config/api/model-config-api', () => ({
  modelConfigApi: {},
}))

const providers: ModelProviderInfo[] = [
  {
    provider: 'deepseek',
    name: 'DeepSeek',
    defaultBaseUrl: 'https://api.deepseek.com/v1',
    defaultModel: 'deepseek-chat',
    requiresBaseUrl: false,
    docsUrl: 'https://api-docs.deepseek.com',
  },
  {
    provider: 'fastgpt',
    name: 'FastGPT',
    defaultBaseUrl: null,
    defaultModel: null,
    requiresBaseUrl: true,
    docsUrl: 'https://doc.fastgpt.io',
  },
]

const savedConfig: ModelConfigView = {
  provider: 'deepseek',
  model: 'deepseek-chat',
  apiBase: null,
  keyHint: '1234',
  hasApiKey: true,
  isEnabled: true,
}

function createApi(overrides: Partial<ModelConfigApi> = {}): ModelConfigApi {
  return {
    listProviders: vi.fn().mockResolvedValue(providers),
    getConfig: vi.fn().mockResolvedValue(null),
    saveConfig: vi.fn().mockResolvedValue(savedConfig),
    removeConfig: vi.fn().mockResolvedValue(undefined),
    verifyConfig: vi.fn().mockResolvedValue({ ok: true, code: null }),
    ...overrides,
  }
}

function createFixture(overrides: Partial<ModelConfigApi> = {}) {
  const store = createModelConfigStore()
  const controller = createModelConfigController({ api: createApi(overrides), store })
  return { store, controller }
}

describe('modelConfigController', () => {
  it('loads providers and applies provider defaults on selection', async () => {
    const { store, controller } = createFixture()
    await controller.load()

    expect(store.getState().phase).toBe('ready')
    expect(store.getState().providers).toHaveLength(2)

    store.getState().selectProvider('deepseek')
    expect(store.getState().draft.provider).toBe('deepseek')
    expect(store.getState().draft.model).toBe('deepseek-chat')
    expect(store.getState().draft.apiBase).toBe('https://api.deepseek.com/v1')
  })

  it('requires base url and api key flow through save', async () => {
    const saveConfig = vi.fn().mockResolvedValue(savedConfig)
    const api = createApi({ saveConfig })
    const store = createModelConfigStore()
    const controller = createModelConfigController({ api, store })
    await controller.load()

    store.getState().selectProvider('fastgpt')
    store.getState().updateDraft({ model: 'app', apiKey: 'sk-test-1234' })
    const didSaveIncomplete = await controller.save()
    expect(didSaveIncomplete).toBe(false)
    expect(store.getState().error?.code).toBe('MODEL_CONFIG_INCOMPLETE')

    store.getState().updateDraft({ apiBase: 'https://fastgpt.example.com' })
    const didSave = await controller.save()
    expect(didSave).toBe(true)
    expect(saveConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        provider: 'fastgpt',
        apiBase: 'https://fastgpt.example.com',
        apiKey: 'sk-test-1234',
      }),
    )
    expect(store.getState().draft.apiKey).toBe('')
    expect(store.getState().config?.keyHint).toBe('1234')
  })

  it('keeps stored key when api key is left empty', async () => {
    const saveConfig = vi.fn().mockResolvedValue(savedConfig)
    const api = createApi({
      getConfig: vi.fn().mockResolvedValue(savedConfig),
      saveConfig,
    })
    const store = createModelConfigStore()
    const controller = createModelConfigController({ api, store })
    await controller.load()

    expect(store.getState().draft.apiKey).toBe('')
    store.getState().updateDraft({ model: 'deepseek-reasoner' })
    const didSave = await controller.save()
    expect(didSave).toBe(true)
    expect(saveConfig).toHaveBeenCalledWith(expect.objectContaining({ apiKey: '' }))
  })

  it('verifies and removes the stored config', async () => {
    const api = createApi({
      getConfig: vi.fn().mockResolvedValue(savedConfig),
      verifyConfig: vi.fn().mockResolvedValue({ ok: false, code: 'MODEL_AUTH_FAILED' }),
    })
    const store = createModelConfigStore()
    const controller = createModelConfigController({ api, store })
    await controller.load()

    const verifyResult = await controller.verify()
    expect(verifyResult).toEqual({ ok: false, code: 'MODEL_AUTH_FAILED' })
    expect(store.getState().error?.code).toBe('MODEL_AUTH_FAILED')

    const didRemove = await controller.remove()
    expect(didRemove).toBe(true)
    expect(store.getState().config).toBeNull()
    expect(store.getState().draft.provider).toBeNull()
  })
})
