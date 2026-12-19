import type { ReactElement } from 'react'

import { Text, View } from '@/shared/ui/shell'
import { Markdown } from '@/shared/ui/markdown/Markdown'

import '@/styles/shared/ui/chat/blocks.scss'

import type { ChatCardBlockProps } from './chat-card-block.model'

export function ChatCardBlock({ block }: ChatCardBlockProps): ReactElement {
  return (
    <View className='chat-block chat-block__card'>
      <Text className='chat-block__card-title'>{block.title}</Text>
      <Markdown text={block.body} />
    </View>
  )
}
