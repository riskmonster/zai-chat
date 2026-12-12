export interface CustomTabItem {
  pagePath: string
  iconPath: string
  selectedIconPath: string
  text: string
}

export interface CustomTabBarProps {
  selectedIndex: number
  tabs: readonly CustomTabItem[]
  onSwitchTab: (index: number) => void
}

export const CUSTOM_TAB_BAR_ITEMS: readonly CustomTabItem[] = [
  {
    pagePath: '/pages/chat/index',
    iconPath: '../assets/tabbar/chat.png',
    selectedIconPath: '../assets/tabbar/chat-active.png',
    text: '对话',
  },
  {
    pagePath: '/pages/skills/index',
    iconPath: '../assets/tabbar/skills.png',
    selectedIconPath: '../assets/tabbar/skills-active.png',
    text: '技能',
  },
  {
    pagePath: '/pages/me/index',
    iconPath: '../assets/tabbar/me.png',
    selectedIconPath: '../assets/tabbar/me-active.png',
    text: '我的',
  },
]

export function getCurrentTabIndex(route: string): number {
  const index = CUSTOM_TAB_BAR_ITEMS.findIndex((item) =>
    route.includes(item.pagePath.replace(/^\//, '')),
  )
  return index >= 0 ? index : 0
}
