import type { ReactElement } from 'react'

import { useMenuCell } from './hooks/useMenuCell'
import type { MenuCellProps } from './models/menu-cell.model'
import MenuCellView from './views/MenuCellView'

export function MenuCell(props: MenuCellProps): ReactElement {
  const controller = useMenuCell(props)

  return <MenuCellView {...controller} />
}
