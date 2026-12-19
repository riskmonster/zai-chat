import type { ReactElement } from 'react'

import { Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/blocks.scss'

import type { ChatListBlockProps } from './chat-list-block.model'

export function ChatListBlock({ block }: ChatListBlockProps): ReactElement {
  return (
    <View className='chat-block chat-block__list'>
      {block.items.map((item, itemIndex) => (
        <View
          key={itemIndex}
          className='chat-block__list-item'
        >
          <Text className='chat-block__list-marker'>·</Text>
          <Text className='chat-block__list-text'>{item}</Text>
        </View>
      ))}
    </View>
  )
}
