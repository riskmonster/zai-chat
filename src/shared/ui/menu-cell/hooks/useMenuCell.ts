import { useState } from 'react'
import { Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { createMenuCellStore } from '../menu-cell.store'
import type { MenuCellController, MenuCellItem, MenuCellProps } from '../models/menu-cell.model'

export function useMenuCell(props: MenuCellProps): MenuCellController {
  const { icon, label, items = [], url, onPress, className = '' } = props
  const hasItems = items.length > 0
  const [cellStore] = useState(() => createMenuCellStore())
  const isInnerOpen = useStore(cellStore, (state) => state.isInnerOpen)
  const isOpen = hasItems && isInnerOpen

  const navigate = (target: string | undefined) => {
    if (target !== undefined && target.length > 0) {
      void Router.navigate({ url: target })
    }
  }

  return {
    model: {
      icon,
      label,
      items,
      hasItems,
      isOpen,
      canPress: !hasItems && (url !== undefined || onPress !== undefined),
      className,
    },
    actions: {
      handleToggle: () => {
        cellStore.getState().setIsInnerOpen(!isOpen)
      },
      handleItemPress: (item: MenuCellItem) => {
        cellStore.getState().setIsInnerOpen(false)
        navigate(item.url)
      },
      handlePress: () => {
        if (onPress !== undefined) {
          onPress()
          return
        }
        navigate(url)
      },
    },
  }
}
