import type { ReactElement } from 'react'

import { Markdown } from '@/shared/ui/markdown/Markdown'
import { View } from '@/shared/ui/shell'

import { ChatCardBlock } from '../atoms/ChatCardBlock'
import { ChatListBlock } from '../atoms/ChatListBlock'
import { ChatSourceBlock } from '../atoms/ChatSourceBlock'
import { ChatTableBlock } from '../atoms/ChatTableBlock'
import type { ChatBlock } from '../../models/chat-content.model'

import type { BlocksRenderProps } from './blocks-render.model'

function renderBlock(block: ChatBlock, index: number, isStreaming: boolean): ReactElement {
  if (block.type === 'markdown') {
    return (
      <Markdown
        isStreaming={isStreaming}
        key={index}
        text={block.text}
      />
    )
  }
  if (block.type === 'card') {
    return (
      <ChatCardBlock
        key={index}
        block={block}
      />
    )
  }
  if (block.type === 'list') {
    return (
      <ChatListBlock
        key={index}
        block={block}
      />
    )
  }
  if (block.type === 'source') {
    return (
      <ChatSourceBlock
        key={index}
        block={block}
      />
    )
  }
  return (
    <ChatTableBlock
      key={index}
      block={block}
    />
  )
}

export function BlocksRender({ render, isStreaming }: BlocksRenderProps): ReactElement {
  const isMarkdownStreaming = isStreaming === true
  return (
    <View className='chat-blocks'>
      {render.blocks.map((block, index) => renderBlock(block, index, isMarkdownStreaming))}
    </View>
  )
}
