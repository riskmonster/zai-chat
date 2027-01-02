import type { ReactNode } from 'react'

import type {
  ChatActionSheetAction,
  ChatRunState,
  ChatScrollEvent,
} from '../../models/chat-composer.model'
import type {
  ChatMessage,
  ChatMessageAction,
  ChatMessageView,
} from '../../models/chat-message.model'

export interface ChatMessageListProps {
  messages: readonly ChatMessage[]
  runState?: ChatRunState | undefined
  isLoading?: boolean | undefined
  /** 消息区顶部的提示条（错误/通知），业务方注入 */
  notice?: ReactNode
  /** 消息列表顶部的常驻工具条（如文档翻译入口），业务方注入 */
  listHeader?: ReactNode
  /** 消息列表末尾的附加内容（如失败重试条），业务方注入 */
  listFooter?: ReactNode
  /** 无消息时的欢迎区，业务方注入 */
  emptyContent?: ReactNode
  /** 长按消息返回的操作项；缺省返回空数组 */
  resolveMessageActions?: ((message: ChatMessage) => readonly ChatMessageAction[]) | undefined
  /** 消息气泡下方的业务注入位（如附件卡片、任务卡片） */
  renderMessageExtra?: ((message: ChatMessage) => ReactNode) | undefined
  onMessageAction?: ((messageId: string, actionId: string) => void) | undefined
}

export interface ChatMessageListModel {
  messages: readonly ChatMessageView[]
  isLoading: boolean
  isEmpty: boolean
  notice: ReactNode
  listHeader: ReactNode
  listFooter: ReactNode
  emptyContent: ReactNode
  scrollIntoView: string
  showJumpToLatest: boolean
  isMessageSheetOpen: boolean
  activeMessage: ChatMessage | null
  messageActions: readonly ChatMessageAction[]
  messageSheetActions: readonly { name: string; value: string }[]
  /** 当前思考中的消息已用时（秒） */
  thinkingSeconds: number
}

export interface ChatMessageListActions {
  handleMessageLongPress: (message: ChatMessage) => void
  handleMessageSheetClose: () => void
  handleMessageActionSelect: (action: ChatActionSheetAction) => void
  handleScroll: (event: ChatScrollEvent) => void
  jumpToLatest: () => void
}

export interface ChatMessageListController {
  model: ChatMessageListModel
  actions: ChatMessageListActions
}
