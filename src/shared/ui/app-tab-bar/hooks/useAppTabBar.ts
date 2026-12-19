import { NavigateType, Router } from 'tarojs-router-next'

import {
  APP_TAB_ITEMS,
  getAppTabItem,
  type AppTabBarModel,
  type AppTabKey,
} from '../models/app-tab-bar.model'

export interface AppTabBarController extends AppTabBarModel {
  onSelect: (key: AppTabKey) => void
}

export function useAppTabBar(activeKey: AppTabKey): AppTabBarController {
  const onSelect = (key: AppTabKey) => {
    if (key === activeKey) {
      return
    }
    const item = getAppTabItem(key)
    void Router.navigate({ url: item.pagePath }, { type: NavigateType.redirectTo })
  }

  return {
    activeKey,
    items: APP_TAB_ITEMS,
    onSelect,
  }
}
