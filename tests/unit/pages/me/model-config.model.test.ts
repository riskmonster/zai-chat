import { describe, expect, it } from 'vitest'

import {
  draftFromConfig,
  isDraftDirty,
  type ModelConfigDraft,
  type ModelConfigView,
} from '@/pages/me/models/model-config.model'

const savedConfig: ModelConfigView = {
  provider: 'deepseek',
  model: 'deepseek-chat',
  apiBase: 'https://api.deepseek.com/v1',
  keyHint: 'sk-...abcd',
  keySource: 'user',
  hasApiKey: true,
  isEnabled: true,
}

function draftOf(config: ModelConfigView | null): ModelConfigDraft {
  return draftFromConfig(config)
}

describe('isDraftDirty', () => {
  it('is clean when draft matches the saved config', () => {
    expect(isDraftDirty(draftOf(savedConfig), savedConfig)).toBe(false)
  })

  it('is clean for an empty draft without config', () => {
    expect(isDraftDirty(draftOf(null), null)).toBe(false)
  })

  it('is dirty when the provider changes', () => {
    const draft = { ...draftOf(savedConfig), provider: 'fastgpt' }
    expect(isDraftDirty(draft, savedConfig)).toBe(true)
  })

  it('is dirty when the model changes', () => {
    const draft = { ...draftOf(savedConfig), model: 'deepseek-reasoner' }
    expect(isDraftDirty(draft, savedConfig)).toBe(true)
  })

  it('is dirty when apiBase changes', () => {
    const draft = { ...draftOf(savedConfig), apiBase: 'https://other.example.com/v1' }
    expect(isDraftDirty(draft, savedConfig)).toBe(true)
  })

  it('is dirty when a new api key is entered', () => {
    const draft = { ...draftOf(savedConfig), apiKey: 'sk-new' }
    expect(isDraftDirty(draft, savedConfig)).toBe(true)
  })

  it('is dirty when managed key toggle differs from saved key source', () => {
    const draft = { ...draftOf(savedConfig), useManagedKey: true }
    expect(isDraftDirty(draft, savedConfig)).toBe(true)
  })

  it('is clean again after the api key input is cleared', () => {
    const draft = { ...draftOf(savedConfig), apiKey: 'sk-new' }
    const cleared = { ...draft, apiKey: '' }
    expect(isDraftDirty(cleared, savedConfig)).toBe(false)
  })

  it('treats platform-key config baseline as managed', () => {
    const platformConfig: ModelConfigView = { ...savedConfig, keySource: 'platform' }
    expect(isDraftDirty(draftOf(platformConfig), platformConfig)).toBe(false)
    const draft = { ...draftOf(platformConfig), useManagedKey: false }
    expect(isDraftDirty(draft, platformConfig)).toBe(true)
  })
})
