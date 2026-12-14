import type { ReactElement } from 'react'

import { useListPage } from './hooks/useListPage'
import type { ListPageProps } from './models/list-page.model'
import ListPageView from './views/ListPageView'

export function ListPage(props: ListPageProps): ReactElement {
  const controller = useListPage(props)

  return <ListPageView {...controller} />
}
