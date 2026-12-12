import Taro from '@tarojs/taro'
import { useMount, usePromise } from 'taro-hooks'

import { CUSTOM_TAB_BAR_ITEMS, type CustomTabBarProps } from './custom-tab-bar.model'
import { useCustomTabBarStore } from './custom-tab-bar.store'

export function useCustomTabBar(): CustomTabBarProps {
  const selectedIndex = useCustomTabBarStore((state) => state.selectedIndex)
  const selectTab = useCustomTabBarStore((state) => state.selectTab)
  const syncRoute = useCustomTabBarStore((state) => state.syncRoute)
  const switchTab = usePromise((options: Parameters<typeof Taro.switchTab>[0]) =>
    Taro.switchTab(options),
  )

  useMount(() => {
    const pages = Taro.getCurrentPages()
    syncRoute(pages[pages.length - 1]?.route ?? '')
  })

  const handleSwitchTab = (index: number) => {
    const target = CUSTOM_TAB_BAR_ITEMS[index]
    if (target === undefined) {
      return
    }
    selectTab(index)
    void switchTab({ url: target.pagePath }).catch(() => undefined)
  }

  return {
    selectedIndex,
    tabs: CUSTOM_TAB_BAR_ITEMS,
    onSwitchTab: handleSwitchTab,
  }
}
