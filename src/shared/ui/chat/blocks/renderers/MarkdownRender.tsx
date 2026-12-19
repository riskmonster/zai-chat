import type { ReactElement } from 'react'

import { Markdown } from '@/shared/ui/markdown/Markdown'

import type { MarkdownRenderProps } from './markdown-render.model'

export function MarkdownRender({ render }: MarkdownRenderProps): ReactElement {
  return <Markdown text={render.text} />
}
