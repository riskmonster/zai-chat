import type { ReactNode } from 'react'

import type { ChatComposerProps } from '../composer/models/chat-composer.model'
import type { ChatMessageListPropsWithRender } from '../message-list/ChatMessageList'

export interface ChatViewProps {
  listProps: ChatMessageListPropsWithRender
  composerProps: ChatComposerProps
  /** 空态入口面板：有值时替代消息列表渲染（消息列表为空态的整块接管） */
  entryContent?: ReactNode | undefined
  className?: string | undefined
}
