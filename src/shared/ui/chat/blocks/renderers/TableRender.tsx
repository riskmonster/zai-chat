import type { ReactElement } from 'react'

import { ChatTableGrid } from '../atoms/ChatTableGrid'

import type { TableRenderProps } from './table-render.model'

export function TableRender({ render }: TableRenderProps): ReactElement {
  return (
    <ChatTableGrid
      columns={render.columns}
      rows={render.rows}
    />
  )
}
