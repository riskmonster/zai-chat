import type { ReactNode } from 'react'

export interface MenuCellItem {
  /** 条目文本 */
  label: string
  /** 条目图标，缺省不渲染图标位 */
  icon?: ReactNode
  /** 跳转路由；由组件内部执行导航 */
  url: string
}

export interface MenuCellProps {
  /** 左侧图标 */
  icon?: ReactNode
  /** 文本 */
  label: string
  /**
   * 手风琴子项；传入非空数组时点击标题展开/收起面板，
   * 不传或为空时整项点击跳转到 url
   */
  items?: readonly MenuCellItem[]
  /** 跳转路由；由组件内部执行导航 */
  url?: string
  /** 动作型条目的点击回调；与 url 二选一，优先级高于 url */
  onPress?: () => void
  className?: string
}

interface MenuCellModel {
  icon: ReactNode
  label: string
  items: readonly MenuCellItem[]
  hasItems: boolean
  isOpen: boolean
  canPress: boolean
  className: string
}

interface MenuCellActions {
  handleToggle: () => void
  handleItemPress: (item: MenuCellItem) => void
  handlePress: () => void
}

export interface MenuCellController {
  model: MenuCellModel
  actions: MenuCellActions
}
