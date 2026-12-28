import type { ReactNode } from 'react'

export type StepsDirection = 'horizontal' | 'vertical'

export interface StepsItem {
  /** 步骤唯一标识，列表渲染 key */
  key: string
  /** 步骤标题 */
  title: string
  /** 步骤描述；仅在需要时渲染第二行 */
  description?: string
  /** 自定义图标，缺省渲染默认圆点 */
  icon?: ReactNode
  /** 禁用态：不参与高亮推进，仅作展示 */
  disabled?: boolean
}

export interface StepsProps {
  /** 步骤列表，按流程顺序排列 */
  items: readonly StepsItem[]
  /** 当前步骤索引（0 起）；-1 表示尚未开始，越界自动收敛 */
  currentIndex: number
  /** 步骤条方向，默认 horizontal */
  direction?: StepsDirection
  /** 水平方向下标签置于圆点下方，默认 false */
  alternativeLabel?: boolean
  /** 点击某一步时回调，参数为该步索引 */
  onStepPress?: (index: number) => void
  className?: string
}

interface StepsModel {
  items: readonly StepsItem[]
  currentIndex: number
  direction: StepsDirection
  alternativeLabel: boolean
  className: string
}

interface StepsActions {
  handleStepPress: (index: number) => void
}

export interface StepsController {
  model: StepsModel
  actions: StepsActions
}

/** 将 currentIndex 收敛到 [-1, items.length - 1]；空列表返回 -1 */
export function resolveStepsIndex(itemCount: number, currentIndex: number): number {
  if (itemCount <= 0) {
    return -1
  }
  return Math.min(Math.max(currentIndex, -1), itemCount - 1)
}
