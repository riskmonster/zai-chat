import { describe, expect, it } from 'vitest'

import {
  messageContentToText,
  toMessageRender,
  type MessageContent,
} from '@/pages/chat/models/chat-types'

describe('messageContentToText', () => {
  it('returns text content unchanged', () => {
    expect(messageContentToText({ type: 'text', text: '你好' })).toBe('你好')
  })

  it('projects blocks envelope into plain text', () => {
    const text = messageContentToText({
      type: 'blocks',
      result: {
        blocks: [
          { type: 'markdown', text: '## 标题' },
          { type: 'card', title: '卡片', body: '正文' },
          { type: 'list', items: ['a', 'b'] },
          { type: 'table', columns: ['列1', '列2'], rows: [['x', 'y']] },
        ],
      },
    })

    expect(text).toContain('## 标题')
    expect(text).toContain('## 卡片\n正文')
    expect(text).toContain('- a\n- b')
    expect(text).toContain('| 列1 | 列2 |')
    expect(text).toContain('| x | y |')
  })

  it('projects markdown envelope content', () => {
    const content: MessageContent = {
      type: 'markdown',
      result: { text: '## 标题\n正文' },
    }
    expect(messageContentToText(content)).toBe('## 标题\n正文')
    expect(toMessageRender(content)).toEqual({ kind: 'markdown', text: '## 标题\n正文' })
  })

  it('projects table envelope content into markdown table text', () => {
    const content: MessageContent = {
      type: 'table',
      result: { columns: ['列1', '列2'], rows: [['x', 'y']] },
    }
    const text = messageContentToText(content)
    expect(text).toContain('| 列1 | 列2 |')
    expect(text).toContain('| x | y |')
    expect(toMessageRender(content)).toEqual({
      kind: 'table',
      columns: ['列1', '列2'],
      rows: [['x', 'y']],
    })
  })

  it('projects form envelope content into field summary', () => {
    const content: MessageContent = {
      type: 'form',
      result: {
        title: '偏好',
        submitLabel: '提交',
        fields: [
          {
            key: 'level',
            label: '水平',
            type: 'select',
            required: true,
            options: ['初级', '高级'],
          },
          { key: 'note', label: '备注', type: 'textarea', required: false },
        ],
      },
    }
    const text = messageContentToText(content)
    expect(text).toContain('## 偏好')
    expect(text).toContain('- 水平（必填）（选项：初级 / 高级）select')
    expect(text).toContain('- 备注textarea')
    expect(toMessageRender(content).kind).toBe('form')
  })

  it('maps plain text content to markdown render', () => {
    expect(toMessageRender({ type: 'text', text: '你好' })).toEqual({
      kind: 'markdown',
      text: '你好',
    })
  })
})
