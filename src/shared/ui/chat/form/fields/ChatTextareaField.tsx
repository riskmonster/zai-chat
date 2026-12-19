import type { ReactElement } from 'react'

import { Text, Textarea, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/form.scss'

import type { ChatFormFieldControlProps } from './fields.model'

export function ChatTextareaField({
  field,
  value,
  error,
  disabled,
  onChange,
}: ChatFormFieldControlProps): ReactElement {
  return (
    <View className='chat-form__field'>
      <Text className='chat-form__label'>
        {field.label}
        {field.required ? <Text className='chat-form__required'>*</Text> : null}
      </Text>
      <Textarea
        autoHeight
        className='chat-form__textarea'
        disabled={disabled}
        placeholder={field.label}
        value={value}
        onChange={(event) => {
          onChange(field.key, event.detail.value)
        }}
      />
      {error.length > 0 ? <Text className='chat-form__error'>{error}</Text> : null}
    </View>
  )
}
