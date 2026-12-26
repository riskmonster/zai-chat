import type { ReactElement } from 'react'

import { FluxdownLite } from '@fluxdown/taro/lite'

import '@/styles/shared/ui/markdown/index.scss'

import { MARKDOWN_THEME } from '../models/markdown.model'
import type { MarkdownViewProps } from './markdown-view.model'

export default function MarkdownView({ model }: MarkdownViewProps): ReactElement {
  const className =
    model.className.length > 0 ? `chat-markdown ${model.className}` : 'chat-markdown'
  return (
    <FluxdownLite
      className={className}
      streaming={model.isStreaming}
      text={model.text}
      theme={MARKDOWN_THEME}
    />
  )
}
