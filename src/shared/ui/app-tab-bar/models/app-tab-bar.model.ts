export type AppTabKey = 'chat' | 'skills' | 'me'

export interface AppTabItem {
  key: AppTabKey
  label: string
  pagePath: string
}

export interface AppTabBarProps {
  active: AppTabKey
}

export interface AppTabBarModel {
  activeKey: AppTabKey
  items: readonly AppTabItem[]
}

export const APP_TAB_ITEMS: readonly AppTabItem[] = [
  { key: 'chat', label: '对话', pagePath: '/pages/chat/index' },
  { key: 'skills', label: '技能', pagePath: '/pages/skills/index' },
  { key: 'me', label: '我的', pagePath: '/pages/me/index' },
]

export function getAppTabItem(key: AppTabKey): AppTabItem {
  const item = APP_TAB_ITEMS.find((entry) => entry.key === key)
  if (item === undefined) {
    throw new Error(`Unknown app tab key: ${key}`)
  }
  return item
}
