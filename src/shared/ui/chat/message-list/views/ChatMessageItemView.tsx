import type { ReactElement } from 'react'

import { Chat as ChatIcon, Progress, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/message-list.scss'

import { ChatRender } from '../../blocks/ChatRender'
import type { ChatRenderContext } from '../../models/chat-content.model'
import { CHAT_MESSAGE_LIST_COPY } from '../../models/chat-message.model'

import type { ChatMessageItemViewProps } from './chat-message-item-view.model'

function renderBubbleContent(props: ChatMessageItemViewProps): ReactElement | null {
  const { message, thinkingPercent } = props
  if (message.isThinking === true) {
    return (
      <View className='chat-message__thinking'>
        <View className='chat-message__thinking-status'>
          <Text className='chat-message__thinking-text'>
            {message.activityLabel ?? CHAT_MESSAGE_LIST_COPY.thinking}
          </Text>
          <View className='chat-message__thinking-dots'>
            <View className='chat-message__thinking-dot' />
            <View className='chat-message__thinking-dot' />
            <View className='chat-message__thinking-dot' />
          </View>
        </View>
        <Progress
          animated
          className='chat-message__thinking-progress'
          label={false}
          percent={thinkingPercent}
          striped
        />
      </View>
    )
  }
  if (message.role === 'assistant') {
    if (message.render === undefined) {
      return null
    }
    const context: ChatRenderContext | undefined =
      props.onFormSubmit === undefined
        ? undefined
        : {
            onFormSubmit: (values) => {
              void props.onFormSubmit?.(message.id, values)
            },
          }
    const content = (
      <ChatRender
        context={context}
        isStreaming={message.isStreaming === true}
        render={message.render}
        renderers={props.renderers}
      />
    )
    if (message.isStreaming === true) {
      return (
        <>
          {content}
          <Text className='chat-message__cursor'>|</Text>
        </>
      )
    }
    return content
  }
  return <Text className='chat-message__text'>{message.text}</Text>
}

export function ChatMessageItemView(props: ChatMessageItemViewProps): ReactElement {
  const { message } = props
  return (
    <View
      className='chat-message__row-wrap'
      onLongPress={props.onLongPress}
    >
      <View className={`chat-message__row chat-message__row--${message.role}`}>
        {message.role === 'assistant' ? (
          <View className='chat-message__avatar'>
            {message.showAvatar ? (
              <ChatIcon
                color='#ffffff'
                size={36}
              />
            ) : null}
          </View>
        ) : null}
        <View
          className={`chat-message__body${
            message.render !== undefined && message.role === 'assistant'
              ? ' chat-message__body--structured'
              : ''
          }`}
        >
          <View
            className={`chat-message__bubble chat-message__bubble--${message.role}${
              message.isErrorState === true ? ' chat-message__bubble--error' : ''
            }${
              message.render !== undefined && message.role === 'assistant'
                ? ' chat-message__bubble--structured'
                : ''
            }`}
          >
            {renderBubbleContent(props)}
            {message.timeLabel !== undefined && message.timeLabel.length > 0 ? (
              <Text className='chat-message__bubble-time'>{message.timeLabel}</Text>
            ) : null}
          </View>
          {props.renderMessageExtra?.(message)}
          {(message.stateLabel?.length ?? 0) > 0 ? (
            <Text
              className={`chat-message__state${
                message.isErrorState === true ? ' chat-message__state--error' : ''
              }`}
            >
              {message.stateLabel}
            </Text>
          ) : null}
        </View>
      </View>
    </View>
  )
}
