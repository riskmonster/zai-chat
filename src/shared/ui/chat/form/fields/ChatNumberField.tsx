import type { ReactElement } from 'react'

import { Field, Input } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/form.scss'

import type { ChatFormFieldControlProps } from './fields.model'

export function ChatNumberField({
  field,
  error,
  disabled,
  isFocused,
}: ChatFormFieldControlProps): ReactElement {
  return (
    <Field
      className='chat-form__field'
      feedback={error.length > 0 ? { status: 'invalid', children: error } : undefined}
      label={field.label}
      name={field.key}
      disabled={disabled}
      required={field.required}
    >
      <Input
        className='chat-form__input'
        clearable
        disabled={disabled}
        focus={isFocused}
        placeholder={`请输入${field.label}`}
        type='number'
      />
    </Field>
  )
}
