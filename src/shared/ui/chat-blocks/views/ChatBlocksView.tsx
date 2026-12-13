import type { ReactElement } from 'react'

import { Text, View } from '@/shared/ui/shell'
import { Markdown } from '@/shared/ui/markdown/Markdown'

import '@/styles/shared/ui/chat-blocks/index.scss'

import type { ChatPanelBlock } from '../../chat-panel/models/chat-panel.model'
import type { ChatBlocksViewProps } from './chat-blocks-view.model'

function renderBlock(block: ChatPanelBlock, index: number): ReactElement {
  if (block.type === 'markdown') {
    return (
      <Markdown
        key={index}
        text={block.text}
      />
    )
  }
  if (block.type === 'card') {
    return (
      <View
        key={index}
        className='chat-blocks__card'
      >
        <Text className='chat-blocks__card-title'>{block.title}</Text>
        <Markdown text={block.body} />
      </View>
    )
  }
  if (block.type === 'list') {
    return (
      <View
        key={index}
        className='chat-blocks__list'
      >
        {block.items.map((item, itemIndex) => (
          <View
            key={itemIndex}
            className='chat-blocks__list-item'
          >
            <Text className='chat-blocks__list-marker'>·</Text>
            <Text className='chat-blocks__list-text'>{item}</Text>
          </View>
        ))}
      </View>
    )
  }
  if (block.type === 'source') {
    const body =
      block.snippet.length > 0 ? `${block.snippet}\n\n[${block.url}](${block.url})` : block.url
    return (
      <View
        key={index}
        className='chat-blocks__card'
      >
        <Text className='chat-blocks__card-title'>{block.title}</Text>
        <Markdown text={body} />
      </View>
    )
  }
  return (
    <View
      key={index}
      className='chat-blocks__table'
    >
      <View className='chat-blocks__table-row chat-blocks__table-row--header'>
        {block.columns.map((column, columnIndex) => (
          <Text
            key={columnIndex}
            className='chat-blocks__table-cell chat-blocks__table-cell--header'
          >
            {column}
          </Text>
        ))}
      </View>
      {block.rows.map((row, rowIndex) => (
        <View
          key={rowIndex}
          className='chat-blocks__table-row'
        >
          {row.map((cell, cellIndex) => (
            <Text
              key={cellIndex}
              className='chat-blocks__table-cell'
            >
              {cell}
            </Text>
          ))}
        </View>
      ))}
    </View>
  )
}

export default function ChatBlocksView({ blocks }: ChatBlocksViewProps): ReactElement {
  return <View className='chat-blocks'>{blocks.map(renderBlock)}</View>
}
