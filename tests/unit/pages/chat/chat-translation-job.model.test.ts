import { describe, expect, it } from 'vitest'

import {
  buildTranslationJobPanelModel,
  isTranslationJobTerminal,
  isTranslationPageContentPending,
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
    cancelRequested: false,
    pages: [
      { pageNo: 1, status: 'succeeded', attempts: 1 },
      { pageNo: 2, status: 'verifying', attempts: 0 },
    ],
    ...overrides,
  }
}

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
      isCancelling: false,
      isDownloading: false,
    })
    expect(model.progressPercent).toBe(50)
    expect(model.pageCount).toBe(2)
    expect(model.succeededCount).toBe(1)
    expect(model.canDownload).toBe(false)
    expect(model.stageSummary).toBe('校验 1')
    expect(model.pageRows[0]?.markdown).toBe('译文')
    expect(model.pageRows[0]?.tone).toBe('success')
    expect(model.pageRows[0]?.status).toBe('succeeded')
    expect(model.pageRows[0]?.charCount).toBe(2)
  })

  it('aggregates stage counts and marks in-progress pages', () => {
    const model = buildTranslationJobPanelModel({
      job: buildJob({
        pages: [
          { pageNo: 1, status: 'succeeded', attempts: 0 },
          { pageNo: 2, status: 'transcribing', attempts: 0 },
          { pageNo: 3, status: 'transcribing', attempts: 0 },
          { pageNo: 4, status: 'needs_review', attempts: 1 },
        ],
      }),
      pageDetails: {},
      expandedPages: new Set(),
      isCancelling: false,
      isDownloading: false,
    })
    expect(model.stageSummary).toBe('转录 2 · 待复核 1')
    expect(isTranslationPageContentPending('transcribing')).toBe(true)
    expect(isTranslationPageContentPending('verifying')).toBe(true)
    expect(isTranslationPageContentPending('succeeded')).toBe(false)
    expect(isTranslationPageContentPending('needs_review')).toBe(false)
    expect(isTranslationPageContentPending('failed')).toBe(false)
  })

  it('allows download only for completed/partial jobs', () => {
    expect(
      buildTranslationJobPanelModel({
        job: buildJob({ status: 'completed' }),
        pageDetails: {},
        expandedPages: new Set(),
        isCancelling: false,
        isDownloading: false,
      }).canDownload,
    ).toBe(true)
    expect(
      buildTranslationJobPanelModel({
        job: buildJob({ status: 'failed' }),
        pageDetails: {},
        expandedPages: new Set(),
        isCancelling: false,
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
