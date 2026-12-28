import type { ReactElement } from 'react'

import { Button, Flex } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/form.scss'

import type { SuggestionChipsViewProps } from './suggestion-chips-view.model'

export default function SuggestionChipsView({
  model,
  actions,
}: SuggestionChipsViewProps): ReactElement | null {
  if (model.suggestions.length === 0) {
    return null
  }
  const rootClassName =
    model.className.length > 0 ? `chat-form__options ${model.className}` : 'chat-form__options'
  return (
    <Flex
      className={rootClassName}
      wrap='wrap'
    >
      {model.suggestions.map((suggestion) => (
        <Button
          key={suggestion}
          className='chat-form__option chat-form__option--chips'
          disabled={model.isDisabled}
          size='small'
          variant='outlined'
          onClick={() => {
            actions.handlePress(suggestion)
          }}
        >
          {suggestion}
        </Button>
      ))}
    </Flex>
  )
}
