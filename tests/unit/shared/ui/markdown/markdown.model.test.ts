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
})
