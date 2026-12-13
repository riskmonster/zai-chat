import type { ReactElement } from 'react'

import { Button, Text, View } from '@/shared/ui/shell'
import { ChatBlocks } from '@/shared/ui/chat-blocks/ChatBlocks'
import { Markdown } from '@/shared/ui/markdown/Markdown'

import '@/styles/shared/ui/chat-blocks/index.scss'
import '@/styles/shared/ui/chat-content/index.scss'

import type { ChatContentViewProps } from './chat-content-view.model'

function renderTable(render: { columns: string[]; rows: string[][] }): ReactElement {
  return (
    <View className='chat-blocks__table'>
      <View className='chat-blocks__table-row chat-blocks__table-row--header'>
        {render.columns.map((column, columnIndex) => (
          <Text
            key={columnIndex}
            className='chat-blocks__table-cell chat-blocks__table-cell--header'
          >
            {column}
          </Text>
        ))}
      </View>
      {render.rows.map((row, rowIndex) => (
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

function renderFormFieldHint(field: { type: string; options?: string[] }): string {
  if (field.type === 'select') {
    return (field.options ?? []).join(' / ')
  }
  if (field.type === 'textarea') {
    return '多行文本'
  }
  if (field.type === 'number') {
    return '数字'
  }
  return '文本'
}

function renderForm(render: {
  title?: string
  submitLabel?: string
  fields: readonly {
    key: string
    label: string
    required: boolean
    type: string
    options?: string[]
  }[]
}): ReactElement {
  return (
    <View className='chat-content__form'>
      {render.title !== undefined && render.title.length > 0 ? (
        <Text className='chat-content__form-title'>{render.title}</Text>
      ) : null}
      {render.fields.map((field) => (
        <View
          key={field.key}
          className='chat-content__form-field'
        >
          <Text className='chat-content__form-label'>
            {field.label}
            {field.required ? <Text className='chat-content__form-required'>*</Text> : null}
          </Text>
          <Text className='chat-content__form-hint'>{renderFormFieldHint(field)}</Text>
        </View>
      ))}
      <Button
        className='chat-content__form-submit'
        disabled
        size='small'
      >
        {render.submitLabel ?? '提交'}
      </Button>
    </View>
  )
}

export default function ChatContentView({ render }: ChatContentViewProps): ReactElement {
  if (render.kind === 'markdown') {
    return <Markdown text={render.text} />
  }
  if (render.kind === 'table') {
    return renderTable(render)
  }
  if (render.kind === 'form') {
    return renderForm(render)
  }
  if (render.kind === 'blocks') {
    return <ChatBlocks blocks={render.blocks} />
  }
  return <ChatBlocks blocks={render.blocks} />
}
