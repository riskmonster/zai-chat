import type { ReactElement } from 'react'

import { Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/blocks.scss'

import type { ChatTableGridProps } from './chat-table-grid.model'

/** 表格网格：table render 与 blocks/table 原子共用，撑满容器宽度 */
export function ChatTableGrid({ columns, rows }: ChatTableGridProps): ReactElement {
  return (
    <View className='chat-block chat-block__table'>
      <View className='chat-block__table-row chat-block__table-row--header'>
        {columns.map((column, columnIndex) => (
          <Text
            key={columnIndex}
            className='chat-block__table-cell chat-block__table-cell--header'
          >
            {column}
          </Text>
        ))}
      </View>
      {rows.map((row, rowIndex) => (
        <View
          key={rowIndex}
          className='chat-block__table-row'
        >
          {row.map((cell, cellIndex) => (
            <Text
              key={cellIndex}
              className='chat-block__table-cell'
            >
              {cell}
            </Text>
          ))}
        </View>
      ))}
    </View>
  )
}
