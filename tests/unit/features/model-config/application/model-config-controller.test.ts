import { describe, expect, it, vi } from 'vitest'

import type { ModelConfigApi } from '@/features/model-config/api/model-config-api'
import { createModelConfigController } from '@/features/model-config/application/model-config-controller'
import type {
  ModelConfigView,
  ModelProviderInfo,
} from '@/features/model-config/model/model-config-types'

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

describe('modelConfigController', () => {
  it('loads providers and applies provider defaults on selection', async () => {
    const controller = createModelConfigController({ api: createApi() })
    await controller.load()

    expect(controller.getState().phase).toBe('ready')
    expect(controller.getState().providers).toHaveLength(2)

    controller.selectProvider('deepseek')
    expect(controller.getState().draft.provider).toBe('deepseek')
    expect(controller.getState().draft.model).toBe('deepseek-chat')
    expect(controller.getState().draft.apiBase).toBe('https://api.deepseek.com/v1')
  })

  it('requires base url and api key flow through save', async () => {
    const saveConfig = vi.fn().mockResolvedValue(savedConfig)
    const api = createApi({ saveConfig })
    const controller = createModelConfigController({ api })
    await controller.load()

    controller.selectProvider('fastgpt')
    controller.updateDraft({ model: 'app', apiKey: 'sk-test-1234' })
    const didSaveIncomplete = await controller.save()
    expect(didSaveIncomplete).toBe(false)
    expect(controller.getState().error?.code).toBe('MODEL_CONFIG_INCOMPLETE')

    controller.updateDraft({ apiBase: 'https://fastgpt.example.com' })
    const didSave = await controller.save()
    expect(didSave).toBe(true)
    expect(saveConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        provider: 'fastgpt',
        apiBase: 'https://fastgpt.example.com',
        apiKey: 'sk-test-1234',
      }),
    )
    expect(controller.getState().draft.apiKey).toBe('')
    expect(controller.getState().config?.keyHint).toBe('1234')
  })

  it('keeps stored key when api key is left empty', async () => {
    const saveConfig = vi.fn().mockResolvedValue(savedConfig)
    const api = createApi({
      getConfig: vi.fn().mockResolvedValue(savedConfig),
      saveConfig,
    })
    const controller = createModelConfigController({ api })
    await controller.load()

    expect(controller.getState().draft.apiKey).toBe('')
    controller.updateDraft({ model: 'deepseek-reasoner' })
    const didSave = await controller.save()
    expect(didSave).toBe(true)
    expect(saveConfig).toHaveBeenCalledWith(expect.objectContaining({ apiKey: '' }))
  })

  it('verifies and removes the stored config', async () => {
    const api = createApi({
      getConfig: vi.fn().mockResolvedValue(savedConfig),
      verifyConfig: vi.fn().mockResolvedValue({ ok: false, code: 'MODEL_AUTH_FAILED' }),
    })
    const controller = createModelConfigController({ api })
    await controller.load()

    const verifyResult = await controller.verify()
    expect(verifyResult).toEqual({ ok: false, code: 'MODEL_AUTH_FAILED' })
    expect(controller.getState().error?.code).toBe('MODEL_AUTH_FAILED')

    const didRemove = await controller.remove()
    expect(didRemove).toBe(true)
    expect(controller.getState().config).toBeNull()
    expect(controller.getState().draft.provider).toBeNull()
  })
})
