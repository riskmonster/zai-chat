import type { ReactElement } from 'react'

import { ArrowDown, ArrowRight, Cell, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/menu-cell/index.scss'

import type { MenuCellItem } from '../models/menu-cell.model'
import type { MenuCellViewProps } from './menu-cell-view.model'

export default function MenuCellView({ model, actions }: MenuCellViewProps): ReactElement {
  const className = ['menu-cell', model.className].filter((part) => part.length > 0).join(' ')

  if (!model.hasItems) {
    return (
      <Cell
        className={className}
        clickable={model.canPress}
        icon={model.icon}
        isLink={model.canPress}
        onClick={actions.handlePress}
        size='large'
        title={model.label}
        titleClass='menu-cell__title'
      />
    )
  }

  return (
    <View className={className}>
      <Cell
        className='menu-cell__head'
        clickable
        extra={
          <View className='menu-cell__arrow'>
            <ArrowDown
              className={
                model.isOpen
                  ? 'menu-cell__arrow-icon menu-cell__arrow-icon--open'
                  : 'menu-cell__arrow-icon'
              }
              size={28}
            />
          </View>
        }
        icon={model.icon}
        isLink={false}
        onClick={actions.handleToggle}
        size='large'
        title={model.label}
        titleClass='menu-cell__title'
      />

      {model.isOpen ? (
        <View className='menu-cell__panel'>
          {model.items.map((item: MenuCellItem) => (
            <View
              key={item.label}
              className='menu-cell__item'
              hoverClass='menu-cell__item--active'
              onClick={() => {
                actions.handleItemPress(item)
              }}
            >
              {item.icon !== undefined ? (
                <View className='menu-cell__item-icon'>{item.icon}</View>
              ) : null}
              <Text className='menu-cell__item-label'>{item.label}</Text>
              <ArrowRight
                className='menu-cell__item-arrow'
                size={24}
              />
            </View>
          ))}
        </View>
      ) : null}
    </View>
  )
}
