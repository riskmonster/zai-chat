import type { ReactElement } from 'react'

import { Add, Button, Skeleton, Text, View } from '@/shared/ui/shell'
import { ListItem } from '@/shared/ui/list-item/ListItem'
import { ListPage } from '@/shared/ui/list-page/ListPage'
import type { ListPageEmptyContent } from '@/shared/ui/list-page/models/list-page.model'
import { SearchBar } from '@/shared/ui/search-bar/SearchBar'

import {
  buildConversationSwipeActions,
  CHAT_LIST_PAGE_COPY,
  CHAT_LIST_SKELETON_ROWS,
  CONVERSATION_SWIPE_ACTION_ID,
} from '../models/chat-list-page.model'
import type { ChatListViewProps } from './chat-list-view.model'

export default function ChatListView({ model, actions }: ChatListViewProps): ReactElement {
  let empty: ListPageEmptyContent | null = null
  if (model.isSearchEmpty) {
    empty = { title: CHAT_LIST_PAGE_COPY.searchEmptyText, image: 'search' }
  } else if (model.isListEmpty) {
    empty = { title: CHAT_LIST_PAGE_COPY.emptyTitle, hint: CHAT_LIST_PAGE_COPY.emptyHint }
  }

  const shouldShowSkeleton =
    model.conversationPhase === 'loading' &&
    model.conversations.length === 0 &&
    model.hiddenConversations.length === 0

  return (
    <View className='chat-list-page'>
      <View className='chat-list-page__search'>
        <SearchBar
          placeholder={CHAT_LIST_PAGE_COPY.searchPlaceholder}
          value={model.query}
          onQueryChange={actions.updateQuery}
        />
      </View>

      {shouldShowSkeleton ? (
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

      {shouldShowSkeleton ? null : (
        <ListPage
          className='conversation-list'
          emptyClassName='chat-list-empty'
          hasMore={model.hasMoreConversations}
          isLoadingMore={model.isLoadingMoreConversations}
          empty={empty}
          onLoadMore={actions.loadMoreConversations}
        >
          {model.conversations.map((conversation) => {
            const isPinned = model.pinnedConversationIds.includes(conversation.id)
            const isUnread = model.unreadConversationIds.includes(conversation.id)
            return (
              <ListItem
                key={conversation.id}
                className='conversation-list__item'
                actions={buildConversationSwipeActions({ isPinned, isUnread })}
                description={conversation.preview}
                mark='AI'
                open={model.expandedConversationId === conversation.id ? 'right' : 'cell'}
                onSwipeOpen={(side) => {
                  if (side === 'right') {
                    actions.toggleConversationSwipe(conversation.id)
                  }
                }}
                onSwipeClose={actions.collapseConversationSwipe}
                onAction={(actionId) => {
                  if (actionId === CONVERSATION_SWIPE_ACTION_ID.togglePin) {
                    actions.togglePinnedConversation(conversation.id)
                  } else if (actionId === CONVERSATION_SWIPE_ACTION_ID.toggleUnread) {
                    actions.setConversationUnread(conversation.id, !isUnread)
                  } else if (actionId === CONVERSATION_SWIPE_ACTION_ID.hide) {
                    actions.hideConversation(conversation)
                  } else {
                    actions.deleteConversation(conversation)
                  }
                }}
                title={conversation.title}
                tone='primary'
                trailing={conversation.timeLabel}
                unread={isUnread}
                onLongPress={() => {
                  actions.manageConversation(conversation)
                }}
                onPress={() => {
                  actions.openHistoryConversation(conversation.id)
                }}
              />
            )
          })}
          {model.hiddenConversations.length > 0 ? (
            <ListItem
              className='conversation-list__item'
              description={CHAT_LIST_PAGE_COPY.hiddenEntryHint}
              mark='隐'
              title={CHAT_LIST_PAGE_COPY.hiddenEntryTitle}
              tone='neutral'
              trailing={String(model.hiddenConversations.length)}
              onPress={actions.openHiddenConversations}
            />
          ) : null}
        </ListPage>
      )}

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
