import { describe, expect, it } from 'vitest'

import {
  composeDocumentMessage,
  FILE_ATTACH_SKILL_IDS,
  splitDocumentText,
} from '@/pages/chat/models/chat-document.model'

describe('splitDocumentText', () => {
  it('returns empty array for blank input', () => {
    expect(splitDocumentText('   \n\n  ')).toEqual([])
  })

  it('keeps short text as a single chunk', () => {
    expect(splitDocumentText('短文本')).toEqual(['短文本'])
  })

  it('splits on paragraph boundaries within the limit', () => {
    const para = '字'.repeat(100)
    const text = [para, para, para].join('\n\n')
    const chunks = splitDocumentText(text, 250)
    expect(chunks).toHaveLength(2)
    expect(chunks[0]).toBe(`${para}\n\n${para}`)
    expect(chunks[1]).toBe(para)
  })

  it('hard-splits oversized paragraphs', () => {
    const text = '字'.repeat(350)
    const chunks = splitDocumentText(text, 100)
    expect(chunks).toHaveLength(4)
    expect(chunks.every((chunk) => chunk.length <= 100)).toBe(true)
  })

  it('normalizes CRLF line endings', () => {
    expect(splitDocumentText('a\r\n\r\nb')).toEqual(['a\n\nb'])
  })
})

describe('composeDocumentMessage', () => {
  it('omits part label for single chunk', () => {
    const message = composeDocumentMessage('paper.txt', '内容', 1, 1)
    expect(message).toBe('请翻译文档《paper.txt》：\n\n内容')
    expect(message).toContain('翻译')
  })

  it('includes part label for multi chunk', () => {
    const message = composeDocumentMessage('paper.txt', '内容', 2, 3)
    expect(message).toContain('（第 2/3 部分）')
  })
})

describe('FILE_ATTACH_SKILL_IDS', () => {
  it('covers the translate skill', () => {
    expect(FILE_ATTACH_SKILL_IDS).toContain('translate')
  })
})
