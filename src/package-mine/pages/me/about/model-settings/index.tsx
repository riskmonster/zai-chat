import type { ReactElement } from 'react'

import '@/styles/package-mine/pages/me/about/model-settings/index.scss'

import { useModelSettingsPage } from './hooks/useModelSettingsPage'
import ModelSettingsView from './views/model-settings-view'

export default function ModelSettingsPage(): ReactElement {
  const controller = useModelSettingsPage()

  return <ModelSettingsView {...controller} />
}
