import { describe, expect, it } from 'vitest'

import { validateMessageContent } from '@/pages/chat/models/chat-render-validator'
import type { MessageContent } from '@/pages/chat/models/chat-types'

describe('validateMessageContent', () => {
  it('accepts a valid text envelope', () => {
    const content: MessageContent = { type: 'text', text: '你好' }
    expect(validateMessageContent(content)).toBe(content)
  })

  it('accepts a valid markdown envelope', () => {
    const content: MessageContent = { type: 'markdown', result: { text: '## 标题' } }
    expect(validateMessageContent(content)).toBe(content)
  })

  it('accepts a valid table envelope', () => {
    const content: MessageContent = {
      type: 'table',
      result: { columns: ['列'], rows: [['值']] },
    }
    expect(validateMessageContent(content)).toBe(content)
  })

  it('accepts a valid form envelope', () => {
    const content: MessageContent = {
      type: 'form',
      result: {
        title: '选择范围',
        fields: [{ key: 'lang', label: '语言', type: 'select', required: true }],
      },
    }
    expect(validateMessageContent(content)).toBe(content)
  })

  it('accepts a valid blocks envelope', () => {
    const content: MessageContent = {
      type: 'blocks',
      result: { blocks: [{ type: 'markdown', text: '开场白' }] },
    }
    expect(validateMessageContent(content)).toBe(content)
  })

  it('degrades a markdown envelope missing its text', () => {
    const content = { type: 'markdown', result: {} } as unknown as MessageContent
    const validated = validateMessageContent(content)
    expect(validated.type).toBe('text')
    expect(validated.type === 'text' && validated.text.length).toBeGreaterThan(0)
  })

  it('degrades an unknown content type', () => {
    const content = { type: 'bogus', result: {} } as unknown as MessageContent
    const validated = validateMessageContent(content)
    expect(validated.type).toBe('text')
  })

  it('degrades a blocks envelope with no blocks', () => {
    const content = { type: 'blocks', result: { blocks: [] } } as unknown as MessageContent
    const validated = validateMessageContent(content)
    expect(validated.type).toBe('text')
  })
})
