import type { ReactElement } from 'react'

import {
  Button,
  Chat,
  Divider,
  Replay,
  ShareOutlined,
  Skeleton,
  Text,
  View,
  VolumeOutlined,
} from '@/shared/ui/shell'

import { CHAT_STARTERS } from '../../model/chat-starters'
import {
  CHAT_MESSAGE_LIST_COPY,
  CHAT_MESSAGE_SKELETON_ROWS,
  type ChatMessageListProps,
} from './ChatMessageList.model'
import { useChatMessageList } from './useChatMessageList'

import './chat-message-list.scss'

export default function ChatMessageList(props: ChatMessageListProps): ReactElement {
  const {
    messages,
    isLoading,
    isEmpty,
    canRetry,
    errorMessage,
    dateLabel,
    latestAssistantId,
    handleRetry,
    handleCopy,
    handleSpeak,
    handleShare,
    handleSelectSuggestion,
  } = useChatMessageList(props)

  if (isLoading && isEmpty) {
    return (
      <View className='chat-message-list chat-message-list--loading'>
        {CHAT_MESSAGE_SKELETON_ROWS.map((row) => (
          <View
            key={row}
            className='chat-message-skeleton'
          >
            <Skeleton
              animate
              avatar
              loading
              row={2}
            />
          </View>
        ))}
      </View>
    )
  }

  if (isEmpty) {
    return (
      <View className='chat-message-list chat-message-list--empty'>
        <View className='chat-message-list__empty-mark'>
          <Chat
            color='#ffffff'
            size={44}
          />
        </View>
        <Text className='chat-message-list__welcome-title'>{CHAT_MESSAGE_LIST_COPY.title}</Text>
        <Text className='chat-message-list__welcome-copy'>
          {CHAT_MESSAGE_LIST_COPY.emptyDescription}
        </Text>
        <View className='chat-message-list__starters'>
          {CHAT_STARTERS.map((prompt) => (
            <Button
              key={prompt}
              block
              className='chat-message-list__starter'
              onClick={() => {
                handleSelectSuggestion(prompt)
              }}
              shape='round'
              variant='outlined'
            >
              {prompt}
            </Button>
          ))}
        </View>
      </View>
    )
  }

  return (
    <View className='chat-message-list'>
      {dateLabel.length > 0 ? (
        <Divider className='chat-message-list__date'>
          <Text>{dateLabel}</Text>
        </Divider>
      ) : null}

      {messages.map((message) => {
        const isLatestAssistant = message.id === latestAssistantId
        return (
          <View
            key={message.id}
            id={`message-${message.id}`}
            className={`chat-message chat-message--${message.role}`}
          >
            {message.role === 'assistant' ? (
              <View className='chat-message__avatar'>
                <Chat
                  color='#087f68'
                  size={30}
                />
              </View>
            ) : null}

            <View className='chat-message__content'>
              <View className='chat-message__bubble'>
                {message.isThinking ? (
                  <Text className='chat-message__thinking'>{CHAT_MESSAGE_LIST_COPY.thinking}</Text>
                ) : (
                  <Text>{message.text}</Text>
                )}
                {message.isStreaming && !message.isThinking ? (
                  <Text className='chat-message__cursor'>
                    {CHAT_MESSAGE_LIST_COPY.streamingCursor}
                  </Text>
                ) : null}
              </View>

              {message.role === 'assistant' &&
              !message.isThinking &&
              !message.isStreaming &&
              message.text.length > 0 ? (
                <View className='chat-message__actions'>
                  <Text className='chat-message__time'>{message.timeLabel}</Text>
                  <Button
                    ariaLabel={CHAT_MESSAGE_LIST_COPY.copy}
                    className='chat-message__action'
                    variant='text'
                    size='mini'
                    onClick={() => {
                      handleCopy(message.text)
                    }}
                  >
                    {CHAT_MESSAGE_LIST_COPY.copy}
                  </Button>
                  {isLatestAssistant ? (
                    <>
                      <Button
                        ariaLabel={CHAT_MESSAGE_LIST_COPY.speak}
                        className='chat-message__action'
                        icon={<VolumeOutlined size={24} />}
                        variant='text'
                        size='mini'
                        onClick={handleSpeak}
                      >
                        {CHAT_MESSAGE_LIST_COPY.speak}
                      </Button>
                      <Button
                        ariaLabel={CHAT_MESSAGE_LIST_COPY.share}
                        className='chat-message__action'
                        icon={<ShareOutlined size={24} />}
                        variant='text'
                        size='mini'
                        onClick={handleShare}
                      >
                        {CHAT_MESSAGE_LIST_COPY.share}
                      </Button>
                      {canRetry ? (
                        <Button
                          ariaLabel={CHAT_MESSAGE_LIST_COPY.retry}
                          className='chat-message__action'
                          icon={<Replay size={24} />}
                          variant='text'
                          size='mini'
                          onClick={handleRetry}
                        >
                          {CHAT_MESSAGE_LIST_COPY.retry}
                        </Button>
                      ) : null}
                    </>
                  ) : null}
                </View>
              ) : null}

              {message.role === 'user' ? (
                <Text className='chat-message__time chat-message__time--user'>
                  {message.timeLabel}
                </Text>
              ) : null}

              {message.stateLabel !== null && message.stateLabel.length > 0 ? (
                <Text
                  className={`chat-message__state${message.isErrorState ? ' chat-message__state--error' : ''}`}
                >
                  {message.stateLabel}
                </Text>
              ) : null}
            </View>
          </View>
        )
      })}

      {canRetry ? (
        <View className='chat-message__error'>
          <Text className='chat-message__error-copy'>{errorMessage}</Text>
          <Button
            className='chat-message__retry'
            variant='text'
            size='small'
            icon={<Replay size={26} />}
            onClick={handleRetry}
          >
            {CHAT_MESSAGE_LIST_COPY.retry}
          </Button>
        </View>
      ) : null}
    </View>
  )
}
