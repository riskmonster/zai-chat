import { describe, expect, it } from 'vitest'

import {
  buildTranslationJobPanelModel,
  isPdfJobTranslationSupported,
  isTranslationJobTerminal,
  resolveTranslationDocType,
  shouldFetchTranslationPageDetail,
  translationBlocksToMarkdown,
  translationStatusTone,
  type ChatTranslationJobDetail,
  type ChatTranslationPageDetail,
} from '@/pages/chat/models/chat-translation-job.model'

function buildJob(overrides: Partial<ChatTranslationJobDetail> = {}): ChatTranslationJobDetail {
  return {
    id: 'job-1',
    filename: 'paper.pdf',
    pageCount: 2,
    status: 'translating',
    docType: 'paper',
    errorCode: null,
    errorMessage: null,
    pages: [
      { pageNo: 1, status: 'succeeded', attempts: 1 },
      { pageNo: 2, status: 'verifying', attempts: 0 },
    ],
    ...overrides,
  }
}

describe('isPdfJobTranslationSupported', () => {
  const params = (entries: readonly (readonly [string, string])[]) =>
    Object.fromEntries(entries) as Record<string, unknown>

  it('only supports Chinese/auto source to Japanese target', () => {
    expect(isPdfJobTranslationSupported(params([['target_lang', '日本語']]))).toBe(true)
    expect(
      isPdfJobTranslationSupported(
        params([
          ['target_lang', '日本語'],
          ['source_lang', '中文'],
        ]),
      ),
    ).toBe(true)
    expect(
      isPdfJobTranslationSupported(
        params([
          ['target_lang', '日本語'],
          ['source_lang', '自动识别'],
        ]),
      ),
    ).toBe(true)
    expect(isPdfJobTranslationSupported(params([['target_lang', 'English']]))).toBe(false)
    expect(
      isPdfJobTranslationSupported(
        params([
          ['target_lang', '日本語'],
          ['source_lang', 'English'],
        ]),
      ),
    ).toBe(false)
  })
})

describe('resolveTranslationDocType', () => {
  it('maps chat doc types to job doc types', () => {
    expect(resolveTranslationDocType('医学文献')).toBe('paper')
    expect(resolveTranslationDocType('学术论文')).toBe('paper')
    expect(resolveTranslationDocType('医学说明书')).toBe('guideline')
    expect(resolveTranslationDocType('病历')).toBe('other')
    expect(resolveTranslationDocType('未知')).toBe('other')
    expect(resolveTranslationDocType(undefined)).toBe('other')
  })
})

describe('translationBlocksToMarkdown', () => {
  it('mirrors backend block markdown rules', () => {
    expect(
      translationBlocksToMarkdown([
        { type: 'title', text: '标题' },
        { type: 'caption', text: '图注' },
        { type: 'para', text: '正文' },
      ]),
    ).toBe('## 标题\n\n*图注*\n\n正文')
    expect(translationBlocksToMarkdown(null)).toBe('')
  })
})

describe('shouldFetchTranslationPageDetail', () => {
  it('fetches only terminal page statuses and only when stale', () => {
    expect(shouldFetchTranslationPageDetail('succeeded', undefined)).toBe(true)
    expect(shouldFetchTranslationPageDetail('needs_review', 'needs_review')).toBe(false)
    expect(shouldFetchTranslationPageDetail('failed', 'verifying')).toBe(true)
    expect(shouldFetchTranslationPageDetail('translating', undefined)).toBe(false)
  })
})

describe('buildTranslationJobPanelModel', () => {
  it('computes progress and page rows', () => {
    const pageDetail: ChatTranslationPageDetail = {
      pageNo: 1,
      status: 'succeeded',
      attempts: 1,
      translatedBlocks: [{ type: 'para', text: '译文' }],
      errorCode: null,
      errorMessage: null,
    }
    const model = buildTranslationJobPanelModel({
      job: buildJob(),
      pageDetails: { 1: pageDetail },
      expandedPages: new Set([1]),
      isDownloading: false,
    })
    expect(model.progressPercent).toBe(50)
    expect(model.pageCount).toBe(2)
    expect(model.succeededCount).toBe(1)
    expect(model.canDownload).toBe(false)
    expect(model.pageRows[0]?.markdown).toBe('译文')
    expect(model.pageRows[0]?.tone).toBe('success')
  })

  it('allows download only for completed/partial jobs', () => {
    expect(
      buildTranslationJobPanelModel({
        job: buildJob({ status: 'completed' }),
        pageDetails: {},
        expandedPages: new Set(),
        isDownloading: false,
      }).canDownload,
    ).toBe(true)
    expect(
      buildTranslationJobPanelModel({
        job: buildJob({ status: 'failed' }),
        pageDetails: {},
        expandedPages: new Set(),
        isDownloading: false,
      }).canDownload,
    ).toBe(false)
  })
})

describe('status helpers', () => {
  it('maps terminal statuses and tones', () => {
    expect(isTranslationJobTerminal('completed')).toBe(true)
    expect(isTranslationJobTerminal('translating')).toBe(false)
    expect(translationStatusTone('needs_review')).toBe('warning')
    expect(translationStatusTone('failed')).toBe('danger')
  })
})
