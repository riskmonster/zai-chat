export interface ProfileHeaderProps {
  /** 头像图片地址，缺省时展示 avatarFallback 文字 */
  avatarUrl?: string
  /** 头像文字兜底（通常取昵称首字） */
  avatarFallback: string
  /** 昵称 */
  name: string
  /** 副标题行（如 ID/微信号），缺省不渲染 */
  idLabel?: string
  /** 次级副标题行（如注册时间），缺省不渲染 */
  metaLabel?: string
  /** 头像点击回调 */
  onAvatarPress?: () => void
  /** 昵称点击回调 */
  onNamePress?: () => void
  /** 副标题行点击回调（如复制 ID） */
  onIdPress?: () => void
  /** 整行背景点击回调（个人信息入口） */
  onHeaderPress?: () => void
  className?: string
}

interface ProfileHeaderModel {
  avatarUrl: string | undefined
  avatarFallback: string
  name: string
  idLabel: string
  metaLabel: string
  hasAvatarPress: boolean
  hasNamePress: boolean
  hasIdPress: boolean
  hasHeaderPress: boolean
  className: string
}

interface ProfileHeaderActions {
  handleAvatarPress: () => void
  handleNamePress: () => void
  handleIdPress: () => void
  handleHeaderPress: () => void
}

export interface ProfileHeaderController {
  model: ProfileHeaderModel
  actions: ProfileHeaderActions
}
