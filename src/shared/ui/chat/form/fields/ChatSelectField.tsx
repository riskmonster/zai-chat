import type { ReactElement } from 'react'

import { Button, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/form.scss'

import { CHAT_FORM_COPY } from '../models/chat-form.model'
import type { ChatFormFieldControlProps } from './fields.model'

/** select 字段：选项以 flex chip 形式内联展示，点击即选 */
export function ChatSelectField({
  field,
  value,
  error,
  disabled,
  onChange,
}: ChatFormFieldControlProps): ReactElement {
  const options = field.options ?? []
  return (
    <View className='chat-form__field'>
      <Text className='chat-form__label'>
        {field.label}
        {field.required ? <Text className='chat-form__required'>*</Text> : null}
      </Text>
      <View className='chat-form__options'>
        {options.map((option) => {
          const isSelected = value === option
          return (
            <Button
              key={option}
              className='chat-form__option'
              color={isSelected ? 'primary' : 'default'}
              disabled={disabled}
              size='small'
              variant='outlined'
              onClick={() => {
                onChange(field.key, option)
              }}
            >
              {option}
            </Button>
          )
        })}
      </View>
      {value.length === 0 && !disabled ? (
        <Text className='chat-form__hint'>{CHAT_FORM_COPY.selectPlaceholder}</Text>
      ) : null}
      {error.length > 0 ? <Text className='chat-form__error'>{error}</Text> : null}
    </View>
  )
}
