import type { ReactElement } from 'react'

import { Markdown } from '@/shared/ui/markdown/Markdown'

import type { MarkdownRenderProps } from './markdown-render.model'

export function MarkdownRender({ render, isStreaming }: MarkdownRenderProps): ReactElement {
  return (
    <Markdown
      isStreaming={isStreaming}
      text={render.text}
    />
  )
}
