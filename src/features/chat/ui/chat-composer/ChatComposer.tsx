import type { ReactElement } from 'react'

import { ArrowUp, Button, StopCircle, Text, Textarea, View } from '@/shared/ui/shell'

import type { ChatComposerProps } from './ChatComposer.model'
import { useChatComposer } from './useChatComposer'

import './chat-composer.scss'

export default function ChatComposer(props: ChatComposerProps): ReactElement {
  const { errorMessage } = props
  const {
    draft,
    isRunning,
    isStopping,
    isSubmitting,
    canSubmit,
    shouldShowCount,
    primaryLabel,
    handleInput,
    handlePrimaryAction,
  } = useChatComposer(props)

  return (
    <View className='chat-composer'>
      <View className='chat-composer__surface'>
        <Textarea
          className='chat-composer-input'
          ariaLabel='输入消息'
          value={draft}
          maxlength={2000}
          autoHeight
          cursorSpacing={24}
          showConfirmBar={false}
          placeholder='输入消息'
          onChange={handleInput}
        />
        <View className='chat-composer-footer'>
          {shouldShowCount ? (
            <Text className='chat-composer-count'>{draft.length}/2000</Text>
          ) : (
            <View className='chat-composer-count-placeholder' />
          )}
          <Button
            ariaLabel={primaryLabel}
            className='chat-composer-send'
            color={isRunning || isStopping ? 'danger' : 'primary'}
            disabled={!isRunning && !canSubmit}
            icon={isRunning || isStopping ? <StopCircle size={30} /> : <ArrowUp size={30} />}
            loading={isSubmitting}
            shape='round'
            size='small'
            onClick={handlePrimaryAction}
          />
        </View>
      </View>
      {errorMessage !== undefined && errorMessage.length > 0 ? (
        <Text className='chat-composer-error'>{errorMessage}</Text>
      ) : null}
    </View>
  )
}
