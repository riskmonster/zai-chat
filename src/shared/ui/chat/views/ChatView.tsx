import type { ReactElement } from 'react'

import { Flex, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/index.scss'

import { ChatComposer } from '../composer/ChatComposer'
import { ChatMessageList } from '../message-list/ChatMessageList'

import type { ChatViewProps } from './chat-view.model'

export default function ChatView({
  listProps,
  composerProps,
  entryContent,
  className,
}: ChatViewProps): ReactElement {
  const rootClassName =
    className !== undefined && className.length > 0 ? `chat ${className}` : 'chat'
  return (
    <Flex
      className={rootClassName}
      direction='column'
    >
      {entryContent !== undefined && entryContent !== null ? (
        <View className='chat__entry'>{entryContent}</View>
      ) : (
        <ChatMessageList {...listProps} />
      )}
      <ChatComposer {...composerProps} />
    </Flex>
  )
}
