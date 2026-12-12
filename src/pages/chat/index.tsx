import type { ReactElement } from 'react'

import { Add, Button, Chat, Skeleton, Text, View } from '@/shared/ui/shell'

import { ChatEmptyState, ConversationList } from '@/features/chat/public'

import { CHAT_LIST_PAGE_COPY, CHAT_LIST_SKELETON_ROWS } from './chat-list-page.model'
import { useChatListPage } from './useChatListPage'

import './index.scss'

export default function ChatListPage(): ReactElement {
  const { model, suggestions, actions } = useChatListPage()

  return (
    <View className='chat-list-page'>
      <View className='chat-list-page__ambient' />

      <View className='chat-list-topbar'>
        <View className='chat-list-brand'>
          <View className='chat-list-brand__mark'>
            <Chat
              color='#ffffff'
              size={32}
            />
          </View>
          <Text className='chat-list-brand__name'>{CHAT_LIST_PAGE_COPY.brand}</Text>
        </View>
        <Button
          className='chat-list-new'
          color='primary'
          icon={<Add size={30} />}
          shape='round'
          size='small'
          onClick={() => {
            actions.startNewConversation()
          }}
        >
          {CHAT_LIST_PAGE_COPY.startConversation}
        </Button>
      </View>

      <View className='chat-list-heading'>
        <Text className='chat-list-title'>{CHAT_LIST_PAGE_COPY.title}</Text>
        <Text className='chat-list-description'>{CHAT_LIST_PAGE_COPY.description}</Text>
      </View>

      <View className='chat-list-section-heading'>
        <Text className='chat-list-section-title'>{CHAT_LIST_PAGE_COPY.recentConversations}</Text>
        <Text className='chat-list-section-meta'>
          {`${String(model.conversations.length)} ${CHAT_LIST_PAGE_COPY.conversationUnit}`}
        </Text>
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
        <ConversationList
          conversations={model.conversations}
          onOpen={actions.openHistoryConversation}
          onManage={actions.manageConversation}
        />
      ) : (
        <ChatEmptyState
          suggestions={suggestions}
          onSelectSuggestion={actions.startNewConversation}
        />
      )}
    </View>
  )
}
