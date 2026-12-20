import { describe, expect, it, vi } from 'vitest'

import { parseJobEvent } from '@/pages/chat/services/translation-stream.service'

vi.mock('@/shared/api/sse', () => ({
  streamSse: vi.fn(() => ({ abort: vi.fn() })),
}))
vi.mock('@/shared/api/openapi-request', () => ({
  getConfiguredAccessToken: () => null,
}))

describe('parseJobEvent', () => {
  it('parses page events with inline translatedBlocks snapshot', () => {
    const event = parseJobEvent(
      JSON.stringify({
        sequence: 12,
        type: 'page',
        jobId: 'job-1',
        data: {
          pageNo: 3,
          status: 'verifying',
          errorCode: null,
          translatedBlocks: [
            { type: 'title', text: '标题' },
            { type: 'para', text: '正文' },
          ],
          charCount: 4,
        },
      }),
    )
    expect(event.type).toBe('page')
    if (event.type !== 'page') {
      return
    }
    expect(event.data.pageNo).toBe(3)
    expect(event.data.status).toBe('verifying')
    expect(event.data.translatedBlocks).toEqual([
      { type: 'title', text: '标题' },
      { type: 'para', text: '正文' },
    ])
    expect(event.data.charCount).toBe(4)
  })

  it('keeps backward compatibility when content fields are absent', () => {
    const event = parseJobEvent(
      JSON.stringify({
        sequence: 4,
        type: 'page',
        jobId: 'job-1',
        data: { pageNo: 1, status: 'transcribing', errorCode: null },
      }),
    )
    expect(event.type).toBe('page')
    if (event.type !== 'page') {
      return
    }
    expect(event.data.translatedBlocks).toBeNull()
    expect(event.data.charCount).toBeNull()
  })

  it('parses job events unchanged', () => {
    const event = parseJobEvent(
      JSON.stringify({
        sequence: 1,
        type: 'job',
        jobId: 'job-1',
        data: { status: 'transcribing' },
      }),
    )
    expect(event.type).toBe('job')
    if (event.type !== 'job') {
      return
    }
    expect(event.data.status).toBe('transcribing')
  })

  it('rejects malformed payloads', () => {
    expect(() => parseJobEvent('not-json')).toThrow('Invalid SSE event')
    expect(() =>
      parseJobEvent(JSON.stringify({ sequence: 1, type: 'page', jobId: 'j', data: {} })),
    ).toThrow('Invalid SSE event')
  })
})
