import { describe, expect, it } from 'vitest'

import {
  catalogItemMeta,
  catalogKindLabel,
  type ChatCatalogItem,
} from '@/shared/ui/chat/entry-guide/models/chat-entry-guide.model'
import { createChatEntryGuideStore } from '@/shared/ui/chat/entry-guide/stores/chat-entry-guide.store'

describe('catalogKindLabel', () => {
  it('maps known kinds to Chinese labels', () => {
    expect(catalogKindLabel('textbook')).toBe('教材')
    expect(catalogKindLabel('drug-label')).toBe('药品说明书')
  })

  it('falls back to the raw kind for unknown values', () => {
    expect(catalogKindLabel('dataset')).toBe('dataset')
  })
})

describe('catalogItemMeta', () => {
  const base: ChatCatalogItem = { kind: 'guideline', title: 't', lang: 'ja' }

  it('joins society, year and journal with separators', () => {
    expect(catalogItemMeta({ ...base, society: 'JSH', year: 2024, journal: 'J Hypertens' })).toBe(
      'JSH · 2024 · J Hypertens',
    )
  })

  it('skips missing metadata', () => {
    expect(catalogItemMeta({ ...base, year: 2020 })).toBe('2020')
    expect(catalogItemMeta(base)).toBe('')
  })

  it('ignores empty strings and nulls', () => {
    expect(catalogItemMeta({ ...base, society: '', journal: null, year: null })).toBe('')
  })
})

describe('createChatEntryGuideStore', () => {
  it('toggles discipline expansion independently', () => {
    const store = createChatEntryGuideStore()

    expect(store.getState().expandedDisciplines).toEqual({})
    store.getState().toggleDiscipline('内科学')
    expect(store.getState().expandedDisciplines['内科学']).toBe(true)
    store.getState().toggleDiscipline('内科学')
    expect(store.getState().expandedDisciplines['内科学']).toBe(false)
    store.getState().toggleDiscipline('外科学')
    expect(store.getState().expandedDisciplines['外科学']).toBe(true)
    expect(store.getState().expandedDisciplines['内科学']).toBe(false)
  })
})
