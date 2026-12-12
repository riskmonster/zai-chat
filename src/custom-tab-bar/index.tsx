import type { ReactElement } from 'react'

import { CustomTabBar } from '@/shared/ui/custom-tab-bar/CustomTabBar'
import { useCustomTabBar } from '@/shared/ui/custom-tab-bar/useCustomTabBar'

export default function CustomTabBarEntry(): ReactElement {
  const props = useCustomTabBar()
  return <CustomTabBar {...props} />
}
