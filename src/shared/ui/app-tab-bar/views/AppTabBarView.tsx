import type { ReactElement, ReactNode } from 'react'

import { AppsOutlined, ChatOutlined, Text, UserOutlined, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/app-tab-bar/index.scss'

import type { AppTabKey } from '../models/app-tab-bar.model'
import type { AppTabBarViewProps } from './app-tab-bar-view.model'

const TAB_ICONS: Record<AppTabKey, ReactNode> = {
  chat: <ChatOutlined size={36} />,
  skills: <AppsOutlined size={36} />,
  me: <UserOutlined size={36} />,
}

export default function AppTabBarView({
  activeKey,
  items,
  onSelect,
}: AppTabBarViewProps): ReactElement {
  return (
    <View className='app-tab-bar'>
      <View className='app-tab-bar__dock'>
        {items.map((item) => {
          const isActive = item.key === activeKey
          return (
            <View
              key={item.key}
              className={`app-tab-bar__item${isActive ? ' is-active' : ''}`}
              onClick={() => {
                onSelect(item.key)
              }}
            >
              <View className='app-tab-bar__halo' />
              <View className='app-tab-bar__icon'>{TAB_ICONS[item.key]}</View>
              <Text className='app-tab-bar__label'>{item.label}</Text>
            </View>
          )
        })}
      </View>
    </View>
  )
}
