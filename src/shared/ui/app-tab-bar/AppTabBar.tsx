import type { ReactElement } from 'react'

import { useAppTabBar } from './hooks/useAppTabBar'
import type { AppTabBarProps } from './models/app-tab-bar.model'
import AppTabBarView from './views/AppTabBarView'

export function AppTabBar({ active }: AppTabBarProps): ReactElement {
  const controller = useAppTabBar(active)

  return <AppTabBarView {...controller} />
}
