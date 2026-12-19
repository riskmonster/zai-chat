import type { ReactElement } from 'react'

import { Text, View } from '@/shared/ui/shell'
import { Markdown } from '@/shared/ui/markdown/Markdown'

import '@/styles/shared/ui/chat/blocks.scss'

import type { ChatSourceBlockProps } from './chat-source-block.model'

export function ChatSourceBlock({ block }: ChatSourceBlockProps): ReactElement {
  const body =
    block.snippet.length > 0 ? `${block.snippet}\n\n[${block.url}](${block.url})` : block.url
  return (
    <View className='chat-block chat-block__card'>
      <Text className='chat-block__card-title'>{block.title}</Text>
      <Markdown text={body} />
    </View>
  )
}
