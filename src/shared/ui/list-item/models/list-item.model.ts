type ListItemOpenState = 'left' | 'right' | 'cell'
export type ListItemSwipePosition = ListItemOpenState | 'outside'
type ListItemMarkTone = 'primary' | 'secondary' | 'accent' | 'neutral'
export type ListItemActionTone = 'primary' | 'accent' | 'neutral' | 'danger'

interface ListItemAction {
  id: string
  label: string
  tone: ListItemActionTone
}

export interface ListItemProps {
  /** 左侧圆形标记文字 */
  mark: string
  /** 标记底色令牌，默认 primary */
  tone?: ListItemMarkTone
  title: string
  description?: string
  /** 标题行右侧的辅助文本（如时间），不传则不渲染 */
  trailing?: string
  /** 未读标记：在 trailing 右上角显示红点；trailing 为空时不渲染 */
  unread?: boolean
  /** 选中态：整行高亮，用于单选列表（如技能二级分类） */
  selected?: boolean
  /** 右侧滑动揭示的操作项 */
  actions?: readonly ListItemAction[]
  /** 滑动展开态（受控），默认 cell（收起） */
  open?: ListItemOpenState
  /** 滑开到 left/right 时回调 */
  onSwipeOpen?: (side: 'left' | 'right') => void
  /** 滑动收起时回调 */
  onSwipeClose?: () => void
  /** 点击操作项回调，参数为 action.id */
  onAction?: (actionId: string) => void
  /** 点击条目主体回调 */
  onPress?: () => void
  /** 长按条目主体回调 */
  onLongPress?: () => void
  className?: string
}

interface ListItemModel {
  mark: string
  tone: ListItemMarkTone
  title: string
  description: string
  trailing: string
  unread: boolean
  selected: boolean
  actions: readonly ListItemAction[]
  open: ListItemOpenState
  className: string
}

interface ListItemActions {
  handleOpen: (position: ListItemSwipePosition) => void
  handleClose: () => void
  handleAction: (action: ListItemAction) => void
  handlePress: () => void
  handleLongPress: () => void
}

export interface ListItemController {
  model: ListItemModel
  actions: ListItemActions
}
