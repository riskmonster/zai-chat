import type { ReactElement } from 'react'

import { View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/index.scss'

import { ChatComposer } from '../composer/ChatComposer'
import { ChatMessageList } from '../message-list/ChatMessageList'

import type { ChatViewProps } from './chat-view.model'

export default function ChatView({
  listProps,
  composerProps,
  className,
}: ChatViewProps): ReactElement {
  const rootClassName =
    className !== undefined && className.length > 0 ? `chat ${className}` : 'chat'
  return (
    <View className={rootClassName}>
      <ChatMessageList {...listProps} />
      <ChatComposer {...composerProps} />
    </View>
  )
}
