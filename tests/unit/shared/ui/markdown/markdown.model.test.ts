import { describe, expect, it } from 'vitest'

import { MARKDOWN_THEME, toMarkdownModel } from '@/shared/ui/markdown/models/markdown.model'

interface MarkdownThemeTokens {
  tokens: {
    heading: { h1: { fontSize: string } }
    paragraph: { marginBottom: string }
    code: { fontSize: string }
    radius: { lg: string }
  }
}

describe('markdown model', () => {
  it('maps the complete chat reading theme to global tokens', () => {
    const theme = MARKDOWN_THEME as readonly ['light', MarkdownThemeTokens]
    const tokens = theme[1].tokens

    expect(tokens.heading.h1.fontSize).toBe('var(--app-font-size-2xl)')
    expect(tokens.paragraph.marginBottom).toBe('var(--app-space-4)')
    expect(tokens.code.fontSize).toBe('var(--app-font-size-sm)')
    expect(tokens.radius.lg).toBe('var(--app-radius-lg)')
  })

  it('normalizes optional props', () => {
    expect(toMarkdownModel({ text: '正文' })).toEqual({
      text: '正文',
      isStreaming: false,
      className: '',
    })
  })

  it('extracts display text from a leaked envelope payload', () => {
    const leaked = '{"type":"json_object","result":{"text":"真实答案"}}'
    expect(toMarkdownModel({ text: leaked }).text).toBe('真实答案')
  })

  it('extracts markdown from leaked blocks envelope', () => {
    const leaked =
      '{"type":"blocks","result":{"blocks":[{"type":"markdown","text":"开场"},{"type":"list","items":["甲","乙"]}]}}'
    expect(toMarkdownModel({ text: leaked }).text).toBe('开场\n\n- 甲\n- 乙')
  })

  it('decodes literal escape sequences outside code fences', () => {
    const text = '第一行\\n\\n第二行'
    expect(toMarkdownModel({ text }).text).toBe('第一行\n\n第二行')
  })

  it('keeps literal escapes inside fenced code blocks', () => {
    const text = '说明\\n\\n```js\nconst s = "a\\nb"\n```'
    expect(toMarkdownModel({ text }).text).toBe('说明\n\n```js\nconst s = "a\\nb"\n```')
  })

  it('keeps single literal backslash-n sequences untouched', () => {
    const text = '路径 C:\\new\\folder 保留'
    expect(toMarkdownModel({ text }).text).toBe(text)
  })
})
