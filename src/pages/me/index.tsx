import type { ReactElement } from 'react'

import '@/styles/pages/me/index.scss'

import { useMePage } from './hooks/useMePage'
import MeView from './views/me-view'

export default function MePage(): ReactElement {
  const controller = useMePage()

  return <MeView {...controller} />
}
