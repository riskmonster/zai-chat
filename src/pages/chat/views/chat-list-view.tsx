import type { ReactElement } from 'react'

import { Add, Button, Skeleton, Text, View } from '@/shared/ui/shell'
import { ListItem } from '@/shared/ui/list-item/ListItem'
import { SearchBar } from '@/shared/ui/search-bar/SearchBar'

import { CHAT_LIST_PAGE_COPY, CHAT_LIST_SKELETON_ROWS } from '../models/chat-list-page.model'
import type { ChatListViewProps } from './chat-list-view.model'

export default function ChatListView({ model, actions }: ChatListViewProps): ReactElement {
  return (
    <View className='chat-list-page'>
      <View className='chat-list-page__search'>
        <SearchBar
          placeholder={CHAT_LIST_PAGE_COPY.searchPlaceholder}
          value={model.query}
          onQueryChange={actions.updateQuery}
        />
      </View>

      {model.conversationPhase === 'loading' ? (
        <View className='chat-list-loading'>
          <Text className='chat-list-status'>{CHAT_LIST_PAGE_COPY.loading}</Text>
          {CHAT_LIST_SKELETON_ROWS.map((row) => (
            <View
              key={row}
              className='chat-list-skeleton'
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

      {model.conversationError !== null && model.conversationError.length > 0 ? (
        <View className='chat-list-error'>
          <Text className='chat-list-error__copy'>{model.conversationError}</Text>
          <Button
            className='chat-list-error__retry'
            variant='text'
            size='small'
            onClick={actions.reloadConversations}
          >
            {CHAT_LIST_PAGE_COPY.retry}
          </Button>
        </View>
      ) : null}

      {model.conversations.length > 0 ? (
        <View className='conversation-list'>
          {model.conversations.map((conversation) => (
            <ListItem
              key={conversation.id}
              className='conversation-list__item'
              description={conversation.preview}
              mark='AI'
              title={conversation.title}
              tone='primary'
              trailing={conversation.timeLabel}
              onLongPress={() => {
                actions.manageConversation(conversation)
              }}
              onPress={() => {
                actions.openHistoryConversation(conversation.id)
              }}
            />
          ))}
        </View>
      ) : null}

      {model.isSearchEmpty ? (
        <View className='chat-list-search-empty'>
          <Text className='chat-list-search-empty__text'>
            {CHAT_LIST_PAGE_COPY.searchEmptyText}
          </Text>
        </View>
      ) : null}

      {model.isListEmpty ? (
        <View className='chat-list-empty'>
          <Text className='chat-list-empty__title'>{CHAT_LIST_PAGE_COPY.emptyTitle}</Text>
          <Text className='chat-list-empty__hint'>{CHAT_LIST_PAGE_COPY.emptyHint}</Text>
        </View>
      ) : null}

      <Button
        className='chat-list-fab'
        color='primary'
        onClick={() => {
          actions.startNewConversation()
        }}
      >
        <Add size={44} />
      </Button>
    </View>
  )
}
