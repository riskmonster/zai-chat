import type { ReactElement } from 'react'

import { Button, Flex, Form, Text } from '@/shared/ui/shell'

import { ChatCascadeField } from '../fields/ChatCascadeField'
import { ChatNumberField } from '../fields/ChatNumberField'
import { ChatSelectField } from '../fields/ChatSelectField'
import { ChatTextareaField } from '../fields/ChatTextareaField'
import { ChatTextField } from '../fields/ChatTextField'
import { CHAT_FORM_COPY } from '../models/chat-form.model'

import type { ChatFormViewProps } from './chat-form-view.model'

function renderField(
  props: ChatFormViewProps,
  field: ChatFormViewProps['form']['fields'][number],
): ReactElement {
  const controlProps = {
    field,
    error: props.controller.errors[field.key] ?? '',
    disabled: props.disabled === true || props.controller.isSubmitting,
    isFocused: props.controller.focusFieldKey === field.key,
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
        isExpanded={props.controller.activeSelectKey === field.key}
        value={props.controller.values[field.key] ?? ''}
        onChange={props.controller.setValue}
        onToggleExpand={() => {
          props.controller.toggleSelect(field.key)
        }}
      />
    )
  }
  if (field.type === 'cascade') {
    return (
      <ChatCascadeField
        key={field.key}
        {...controlProps}
        resolveOptions={props.resolveFormOptions}
        value={props.controller.values[field.key] ?? ''}
        onChange={props.controller.setValue}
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
  const handleValuesChange = (
    _changedValues: Record<string, unknown>,
    allValues: Record<string, unknown>,
  ): void => {
    controller.setValues(allValues)
  }
  return (
    <Form
      className='chat-form__form'
      labelAlign='top'
      values={controller.values}
      onValuesChange={handleValuesChange}
    >
      <Flex
        className='chat-form'
        direction='column'
      >
        <Flex
          align='center'
          className='chat-form__header'
          justify='space-between'
        >
          <Text className='chat-form__title'>{form.title ?? CHAT_FORM_COPY.defaultTitle}</Text>
          <Text className='chat-form__required-hint'>{CHAT_FORM_COPY.requiredHint}</Text>
        </Flex>
        <Flex
          className='chat-form__fields'
          direction='column'
        >
          {form.fields.map((field) => renderField(props, field))}
        </Flex>
        <Button
          block
          className='chat-form__submit'
          disabled={props.disabled === true || controller.isSubmitting}
          loading={controller.isSubmitting}
          onClick={controller.submit}
        >
          {form.submitLabel ?? CHAT_FORM_COPY.submitLabel}
        </Button>
      </Flex>
    </Form>
  )
}
