import { describe, expect, it } from 'vitest'

import {
  catalogItemMeta,
  catalogItemSelection,
  catalogKindLabel,
  groupCatalogByLang,
  type ChatCatalogDiscipline,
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
  const base: ChatCatalogItem = {
    kind: 'guideline',
    title: 't',
    lang: 'ja',
    corpusPath: 'jp/x/guideline/t.pdf',
  }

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

describe('groupCatalogByLang', () => {
  const item = (lang: ChatCatalogItem['lang'], title: string): ChatCatalogItem => ({
    kind: 'textbook',
    title,
    lang,
    corpusPath: `${lang}/x/${title}.pdf`,
  })
  const catalog: ChatCatalogDiscipline[] = [
    {
      name: '内科学',
      items: [item('zh', '内科学'), item('ja', '内科学JP')],
    },
    { name: '儿科学', items: [item('ja', '儿科学JP')] },
  ]

  it('groups disciplines under their language layer', () => {
    const groups = groupCatalogByLang(catalog)
    expect(groups.map((group) => group.lang)).toEqual(['zh', 'ja'])
    expect(groups[0]?.disciplines.map((d) => d.name)).toEqual(['内科学'])
    expect(groups[0]?.disciplines[0]?.items.map((i) => i.title)).toEqual(['内科学'])
    expect(groups[1]?.disciplines.map((d) => d.name)).toEqual(['内科学', '儿科学'])
    expect(groups[1]?.disciplines[1]?.items.map((i) => i.title)).toEqual(['儿科学JP'])
  })

  it('returns empty groups when catalog is empty', () => {
    expect(groupCatalogByLang([])).toEqual([])
  })
})

describe('catalogItemSelection', () => {
  const base: ChatCatalogItem = {
    kind: 'guideline',
    title: '高血压管理指南',
    lang: 'ja',
    corpusPath: 'jp/内科学/guideline/x.pdf',
  }

  it('maps zh/ja items onto skill lang params and presets the cascade', () => {
    const zh = catalogItemSelection('内科学', { ...base, lang: 'zh' })
    expect(zh?.params).toEqual({
      lang: '中文',
      discipline: '内科学',
      document: '高血压管理指南',
    })
    const ja = catalogItemSelection('内科学', base)
    expect(ja?.params.lang).toBe('日本語')
    expect(ja?.draft).toContain('高血压管理指南')
  })

  it('returns undefined for en items without a lang enum member', () => {
    expect(catalogItemSelection('内科学', { ...base, lang: 'en' })).toBeUndefined()
  })
})

describe('createChatEntryGuideStore', () => {
  it('toggles discipline expansion independently', () => {
    const store = createChatEntryGuideStore()

    expect(store.getState().expandedDisciplines).toEqual({})
    store.getState().toggleDiscipline('zh:内科学')
    expect(store.getState().expandedDisciplines['zh:内科学']).toBe(true)
    store.getState().toggleDiscipline('zh:内科学')
    expect(store.getState().expandedDisciplines['zh:内科学']).toBe(false)
    store.getState().toggleDiscipline('ja:内科学')
    expect(store.getState().expandedDisciplines['ja:内科学']).toBe(true)
    expect(store.getState().expandedDisciplines['zh:内科学']).toBe(false)
  })
})
