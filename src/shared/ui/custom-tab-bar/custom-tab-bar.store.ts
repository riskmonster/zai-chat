import { create } from 'zustand'

import { getCurrentTabIndex } from './custom-tab-bar.model'

interface CustomTabBarState {
  selectedIndex: number
  selectTab: (index: number) => void
  syncRoute: (route: string) => void
}

export const useCustomTabBarStore = create<CustomTabBarState>()((set) => ({
  selectedIndex: 0,
  selectTab: (index) => {
    set({ selectedIndex: index })
  },
  syncRoute: (route) => {
    set({ selectedIndex: getCurrentTabIndex(route) })
  },
}))
