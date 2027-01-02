import type { ReactElement } from 'react'

import { usePrivacyPage } from './hooks/usePrivacyPage'
import PrivacyView from './views/privacy-view'

export default function PrivacyPage(): ReactElement {
  const controller = usePrivacyPage()

  return <PrivacyView {...controller} />
}
