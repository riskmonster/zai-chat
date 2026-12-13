import type { ReactElement } from 'react'

import type { MarkdownProps } from './models/markdown.model'
import { toMarkdownModel } from './models/markdown.model'
import MarkdownView from './views/MarkdownView'

export function Markdown(props: MarkdownProps): ReactElement {
  return <MarkdownView model={toMarkdownModel(props)} />
}
