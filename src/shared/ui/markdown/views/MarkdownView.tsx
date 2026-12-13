import type { ReactElement } from 'react'

import { FluxdownLite } from '@fluxdown/taro/lite'

import { MARKDOWN_THEME } from '../models/markdown.model'
import type { MarkdownViewProps } from './markdown-view.model'

export default function MarkdownView({ model }: MarkdownViewProps): ReactElement {
  return (
    <FluxdownLite
      className={model.className}
      streaming={model.isStreaming}
      text={model.text}
      theme={MARKDOWN_THEME}
    />
  )
}
