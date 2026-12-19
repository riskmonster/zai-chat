import type { ReactElement } from 'react'

import { ChatTableGrid } from './ChatTableGrid'
import type { ChatTableBlockProps } from './chat-table-block.model'

export function ChatTableBlock({ block }: ChatTableBlockProps): ReactElement {
  return (
    <ChatTableGrid
      columns={block.columns}
      rows={block.rows}
    />
  )
}
