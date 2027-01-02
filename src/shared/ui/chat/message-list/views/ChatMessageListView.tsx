import type { ReactElement } from 'react'

import { ActionSheet, ArrowDown, Button, ScrollView, Skeleton, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/message-list.scss'

import { CHAT_MESSAGE_LIST_COPY, CHAT_SKELETON_ROWS } from '../../models/chat-message.model'
import { ChatMessageItemView } from './ChatMessageItemView'

import type { ChatMessageListViewProps } from './chat-message-list-view.model'

export default function ChatMessageListView(props: ChatMessageListViewProps): ReactElement {
  const { model, actions } = props
  return (
    <View
      className='chat-message-list'
      id='chat-message-list'
    >
      {model.listHeader !== null && model.listHeader !== undefined ? (
        <View className='chat-message-list__header'>{model.listHeader}</View>
      ) : null}
      <ScrollView
        className='chat-message-list__scroll'
        enableFlex
        enhanced
        scrollIntoView={model.scrollIntoView}
        scrollWithAnimation
        scrollY
        showScrollbar={false}
        onScroll={actions.handleScroll}
      >
        <View className='chat-message-list__messages'>
          {model.notice !== null && model.notice !== undefined ? (
            <View className='chat-message-list__notice'>{model.notice}</View>
          ) : null}

          {model.isLoading && model.isEmpty ? (
            <View className='chat-message-list__loading'>
              {CHAT_SKELETON_ROWS.map((row) => (
                <View
                  key={row}
                  className='chat-message-list__skeleton'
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
          ) : null}

          {!model.isLoading && model.isEmpty ? (
            <View className='chat-message-list__empty'>{model.emptyContent}</View>
          ) : null}

          {!model.isEmpty
            ? model.messages.map((message, index) => {
                const previous = model.messages[index - 1]
                const isGrouped = previous?.role === message.role
                return (
                  <View
                    key={message.id}
                    className={`chat-message-list__item${
                      isGrouped ? ' chat-message-list__item--grouped' : ''
                    }${
                      message.layoutMode === 'document' ? ' chat-message-list__item--document' : ''
                    }`}
                  >
                    {message.dayLabel !== undefined && message.dayLabel.length > 0 ? (
                      <View className='chat-message-list__day'>
                        <Text className='chat-message-list__day-text'>{message.dayLabel}</Text>
                      </View>
                    ) : null}
                    <ChatMessageItemView
                      message={message}
                      activeThinkingSeconds={model.thinkingSeconds}
                      renderers={props.renderers}
                      renderMessageExtra={props.renderMessageExtra}
                      onFormSubmit={props.onFormSubmit}
                      resolveFormOptions={props.resolveFormOptions}
                      onLongPress={() => {
                        actions.handleMessageLongPress(message)
                      }}
                    />
                  </View>
                )
              })
            : null}

          {model.listFooter !== null && model.listFooter !== undefined ? (
            <View className='chat-message-list__footer'>{model.listFooter}</View>
          ) : null}

          <View
            key={model.scrollIntoView}
            id={model.scrollIntoView}
            className='chat-message-list__anchor'
          />
        </View>
      </ScrollView>

      {model.showJumpToLatest ? (
        <View className='chat-message-list__jump'>
          <Button
            className='chat-message-list__jump-button'
            color='primary'
            icon={<ArrowDown size={26} />}
            shape='round'
            size='small'
            onClick={actions.jumpToLatest}
          >
            {CHAT_MESSAGE_LIST_COPY.jumpToLatest}
          </Button>
        </View>
      ) : null}

      <ActionSheet
        actions={[...model.messageSheetActions]}
        cancelText={CHAT_MESSAGE_LIST_COPY.cancel}
        description={CHAT_MESSAGE_LIST_COPY.messageSheetTitle}
        open={model.isMessageSheetOpen}
        safeArea='bottom'
        onClose={actions.handleMessageSheetClose}
        onSelect={actions.handleMessageActionSelect}
      />
    </View>
  )
}
