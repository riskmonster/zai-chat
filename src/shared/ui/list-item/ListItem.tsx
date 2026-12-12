import type { ReactElement } from 'react'

import { useListItem } from './hooks/useListItem'
import type { ListItemProps } from './models/list-item.model'
import ListItemView from './views/ListItemView'

export function ListItem(props: ListItemProps): ReactElement {
  const controller = useListItem(props)

  return <ListItemView {...controller} />
}
