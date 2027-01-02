import type { ReactElement } from 'react'

import { Chat as ChatIcon, Flex, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/message-list.scss'

import { ChatRender } from '../../blocks/ChatRender'
import type { ChatRenderContext } from '../../models/chat-content.model'
import { CHAT_MESSAGE_LIST_COPY, formatThinkingDoneLabel } from '../../models/chat-message.model'

import type { ChatMessageItemViewProps } from './chat-message-item-view.model'

function renderBubbleContent(props: ChatMessageItemViewProps): ReactElement | null {
  const { message, activeThinkingSeconds } = props
  if (message.isThinking === true) {
    return (
      <View className='chat-message__thinking'>
        <View className='chat-message__thinking-status'>
          <Text className='chat-message__thinking-text'>{`${
            message.activityLabel ?? CHAT_MESSAGE_LIST_COPY.thinking
          } · ${String(activeThinkingSeconds)}s`}</Text>
          <View className='chat-message__thinking-dots'>
            <View className='chat-message__thinking-dot' />
            <View className='chat-message__thinking-dot' />
            <View className='chat-message__thinking-dot' />
          </View>
        </View>
      </View>
    )
  }
  if (message.role === 'assistant') {
    if (message.render === undefined) {
      return null
    }
    const context: ChatRenderContext | undefined =
      props.onFormSubmit === undefined && props.resolveFormOptions === undefined
        ? undefined
        : {
            ...(props.onFormSubmit === undefined
              ? {}
              : {
                  onFormSubmit: (values: Record<string, string>) => {
                    void props.onFormSubmit?.(message.id, values)
                  },
                }),
            ...(props.resolveFormOptions === undefined
              ? {}
              : { resolveFormOptions: props.resolveFormOptions }),
          }
    const thinkingDoneLabel =
      message.thinkingSeconds !== undefined && message.thinkingSeconds > 0
        ? formatThinkingDoneLabel(message.thinkingSeconds)
        : undefined
    const content = (
      <>
        {thinkingDoneLabel !== undefined ? (
          <Text className='chat-message__thinking-done'>{thinkingDoneLabel}</Text>
        ) : null}
        <ChatRender
          context={context}
          isStreaming={message.isStreaming === true}
          render={message.render}
          renderers={props.renderers}
        />
      </>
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
  const isDocument = message.layoutMode === 'document'
  const extra = props.renderMessageExtra?.(message)
  let roleClass = 'chat-message__row--user'
  if (message.role === 'assistant') {
    roleClass = isDocument ? 'chat-message__row--document' : 'chat-message__row--assistant'
  }
  const plainBubbleClass =
    message.role === 'assistant' && !isDocument ? ' chat-message__bubble--plain' : ''
  return (
    <View
      className={`chat-message__row-wrap${isDocument ? ' chat-message__row-wrap--document' : ''}`}
      onLongPress={props.onLongPress}
    >
      <View className={`chat-message__row ${roleClass}`}>
        {message.role === 'assistant' && !isDocument ? (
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
          className={`chat-message__body ${
            isDocument ? 'chat-message__body--document' : 'chat-message__body--bubble'
          }`}
        >
          {isDocument && message.showAvatar ? (
            <Flex
              align='center'
              className='chat-message__document-header'
            >
              <View className='chat-message__avatar chat-message__avatar--document'>
                <ChatIcon
                  color='#ffffff'
                  size={30}
                />
              </View>
              <Text className='chat-message__document-author'>
                {CHAT_MESSAGE_LIST_COPY.assistantName}
              </Text>
            </Flex>
          ) : null}
          <View
            className={`chat-message__bubble chat-message__bubble--${message.role}${
              message.isErrorState === true ? ' chat-message__bubble--error' : ''
            }${isDocument ? ' chat-message__bubble--document' : ' chat-message__bubble--bubble'}${plainBubbleClass}`}
          >
            {isDocument ? (
              <View className='chat-message__document-content'>{renderBubbleContent(props)}</View>
            ) : (
              renderBubbleContent(props)
            )}
            {message.timeLabel !== undefined && message.timeLabel.length > 0 ? (
              <Text className='chat-message__bubble-time'>{message.timeLabel}</Text>
            ) : null}
          </View>
          {extra !== null && extra !== undefined ? (
            <View
              className={`chat-message__extra${isDocument ? ' chat-message__extra--document' : ''}`}
            >
              {extra}
            </View>
          ) : null}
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
