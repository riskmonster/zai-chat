import type { ReactElement } from 'react'

import { Button, Text, View } from '@/shared/ui/shell'

import { ChatNumberField } from '../fields/ChatNumberField'
import { ChatSelectField } from '../fields/ChatSelectField'
import { ChatTextareaField } from '../fields/ChatTextareaField'
import { ChatTextField } from '../fields/ChatTextField'
import { CHAT_FORM_COPY } from '../models/chat-form.model'

import type { ChatFormViewProps } from './chat-form-view.model'

function renderField(props: ChatFormViewProps, field: ChatFormViewProps['form']['fields'][number]) {
  const controlProps = {
    field,
    value: props.controller.values[field.key] ?? '',
    error: props.controller.errors[field.key] ?? '',
    disabled: props.disabled === true || props.controller.isSubmitting,
    onChange: props.controller.setValue,
  }
  if (field.type === 'textarea') {
    return (
      <ChatTextareaField
        key={field.key}
        {...controlProps}
      />
    )
  }
  if (field.type === 'number') {
    return (
      <ChatNumberField
        key={field.key}
        {...controlProps}
      />
    )
  }
  if (field.type === 'select') {
    return (
      <ChatSelectField
        key={field.key}
        {...controlProps}
      />
    )
  }
  return (
    <ChatTextField
      key={field.key}
      {...controlProps}
    />
  )
}

export default function ChatFormView(props: ChatFormViewProps): ReactElement {
  const { form, controller } = props
  return (
    <View className='chat-form'>
      {form.title !== undefined && form.title.length > 0 ? (
        <Text className='chat-form__title'>{form.title}</Text>
      ) : null}
      {form.fields.map((field) => renderField(props, field))}
      <Button
        block
        className='chat-form__submit'
        disabled={props.disabled === true}
        loading={controller.isSubmitting}
        size='small'
        onClick={controller.submit}
      >
        {form.submitLabel ?? CHAT_FORM_COPY.submitLabel}
      </Button>
    </View>
  )
}
