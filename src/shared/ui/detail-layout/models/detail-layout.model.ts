import type { ReactNode } from 'react'

export type DetailMarkTone = 'primary' | 'secondary' | 'accent' | 'neutral'

export interface DetailLayoutProps {
  /** 左侧标记文字（如技能短标）；与 icon 二选一，icon 优先 */
  mark?: string
  /** 左侧自定义图标；与 mark 二选一 */
  icon?: ReactNode
  /** 标题（必填） */
  title: string
  /** 概要/副标题，缺省不渲染 */
  summary?: string
  /** 标记底色令牌，默认 primary */
  tone?: DetailMarkTone
  /** 中部默认内容：详细描述文本；与 children 二选一，children 优先 */
  description?: string
  /** 中部自定义渲染；提供时替代 description 文本卡片 */
  children?: ReactNode
  /** 底部主按钮文案 */
  actionLabel: string
  /** 主按钮跳转路由；由组件内部执行导航 */
  actionUrl: string
  /** 跳转路由参数，如 { entry: 'new', skill: 'wear' } */
  actionParams?: Record<string, string>
  /** 主按钮 loading 态 */
  actionLoading?: boolean
  /** 主按钮禁用态 */
  actionDisabled?: boolean
  className?: string
}

interface DetailLayoutModel {
  mark: string
  icon: ReactNode
  title: string
  summary: string
  tone: DetailMarkTone
  description: string
  children: ReactNode
  actionLabel: string
  actionUrl: string
  actionParams: Record<string, string>
  isActionLoading: boolean
  isActionDisabled: boolean
  className: string
  hasMark: boolean
  hasSummary: boolean
  /** 中部是否渲染内容区（children 或 description 任一存在） */
  hasBody: boolean
  /** 中部是否走默认描述文本卡片（无 children 且有 description） */
  showDescriptionCard: boolean
}

interface DetailLayoutActions {
  handleAction: () => void
}

export interface DetailLayoutController {
  model: DetailLayoutModel
  actions: DetailLayoutActions
}
