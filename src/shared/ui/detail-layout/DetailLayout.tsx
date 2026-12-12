import type { ReactElement } from 'react'

import { useDetailLayout } from './hooks/useDetailLayout'
import type { DetailLayoutProps } from './models/detail-layout.model'
import DetailLayoutView from './views/DetailLayoutView'

export function DetailLayout(props: DetailLayoutProps): ReactElement {
  const controller = useDetailLayout(props)

  return <DetailLayoutView {...controller} />
}
