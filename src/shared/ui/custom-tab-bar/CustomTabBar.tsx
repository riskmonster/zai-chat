import type { ReactElement } from 'react'

import { CoverImage, CoverView } from '@/shared/ui/shell'

import '@/styles/custom-tab-bar/index.scss'

import type { CustomTabBarProps } from './custom-tab-bar.model'

export function CustomTabBar({
  selectedIndex,
  tabs,
  onSwitchTab,
}: CustomTabBarProps): ReactElement {
  return (
    <CoverView className='custom-tab-bar'>
      {tabs.map((item, index) => (
        <CoverView
          key={item.pagePath}
          className={`custom-tab-bar__item${selectedIndex === index ? ' is-active' : ''}`}
          onClick={() => {
            onSwitchTab(index)
          }}
        >
          <CoverImage
            className='custom-tab-bar__icon'
            src={selectedIndex === index ? item.selectedIconPath : item.iconPath}
          />
          <CoverView className='custom-tab-bar__label'>{item.text}</CoverView>
        </CoverView>
      ))}
    </CoverView>
  )
}
