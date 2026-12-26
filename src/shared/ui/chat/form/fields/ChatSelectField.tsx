import type { ReactElement } from 'react'

import { ArrowDown, Button, Flex, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/form.scss'

import { CHAT_FORM_COPY, resolveChatSelectPresentation } from '../models/chat-form.model'
import type { ChatFormSelectFieldControlProps } from './fields.model'

export function ChatSelectField({
  field,
  value,
  error,
  disabled,
  onChange,
  isExpanded,
  onToggleExpand,
}: ChatFormSelectFieldControlProps): ReactElement {
  const options = field.options ?? []
  const presentation = resolveChatSelectPresentation(options)
  const isPicker = presentation === 'picker'
  const shouldShowOptions = !isPicker || isExpanded
  return (
    <View className='chat-form__field'>
      <Text className='chat-form__label'>
        {field.label}
        {field.required ? <Text className='chat-form__required'>*</Text> : null}
      </Text>
      {isPicker ? (
        <Button
          block
          className='chat-form__picker-trigger'
          color={value.length > 0 ? 'primary' : 'default'}
          disabled={disabled}
          icon={<ArrowDown size={24} />}
          variant='outlined'
          onClick={onToggleExpand}
        >
          <Text className='chat-form__picker-value'>
            {value.length > 0 ? value : CHAT_FORM_COPY.selectPlaceholder}
          </Text>
        </Button>
      ) : null}
      {shouldShowOptions ? (
        <Flex
          className={`chat-form__options chat-form__options--${presentation}`}
          wrap='wrap'
        >
          {options.map((option) => {
            const isSelected = value === option
            return (
              <Button
                key={option}
                className={`chat-form__option chat-form__option--${presentation}${
                  isSelected ? ' chat-form__option--selected' : ''
                }`}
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
        </Flex>
      ) : null}
      {!isPicker && value.length === 0 && !disabled ? (
        <Text className='chat-form__hint'>{CHAT_FORM_COPY.selectPlaceholder}</Text>
      ) : null}
      {error.length > 0 ? <Text className='chat-form__error'>{error}</Text> : null}
    </View>
  )
}
