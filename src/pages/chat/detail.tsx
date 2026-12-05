import type { ReactElement } from 'react'

import { ArrowDown, Button, ScrollView, Text, View } from '@/shared/ui/shell'

import { ChatComposer, ChatMessageList } from '@/features/chat/public'

import { CHAT_DETAIL_PAGE_COPY } from './chat-detail-page.model'
import { useChatDetailPage } from './useChatDetailPage'

import './detail.scss'

export default function ChatDetailPage(): ReactElement {
  const { model, actions } = useChatDetailPage()

  return (
    <View className='chat-detail-page'>
      <ScrollView
        className='chat-detail-scroll'
        enhanced
        scrollIntoView={model.scrollIntoView}
        scrollWithAnimation
        scrollY
        showScrollbar={false}
        onScroll={actions.handleScroll}
      >
        <View className='chat-detail-messages'>
          {model.messageError !== null && model.messageError.length > 0 ? (
            <View className='chat-detail-error'>
              <Text className='chat-detail-error__copy'>{model.messageError}</Text>
              {model.conversationId !== null ? (
                <Button
                  className='chat-detail-error__retry'
                  variant='text'
                  size='small'
                  onClick={actions.reloadMessages}
                >
                  {CHAT_DETAIL_PAGE_COPY.reload}
                </Button>
              ) : null}
            </View>
          ) : null}

          {model.messageError === null || model.messages.length > 0 ? (
            <ChatMessageList
              messages={model.messages}
              isLoading={model.messagePhase === 'loading'}
              canRetry={model.canRetry}
              errorMessage={model.runError}
              onRetry={actions.retryGeneration}
              onSelectSuggestion={actions.sendSuggestedText}
            />
          ) : null}

          <View
            key={model.scrollIntoView}
            id={model.scrollIntoView}
            className='chat-detail-bottom-anchor'
          />
        </View>
      </ScrollView>

      {model.showJumpToLatest ? (
        <Button
          className='chat-detail-jump'
          color='primary'
          icon={<ArrowDown size={26} />}
          shape='round'
          size='small'
          onClick={actions.jumpToLatest}
        >
          {CHAT_DETAIL_PAGE_COPY.jumpToLatest}
        </Button>
      ) : null}

      <ChatComposer
        status={model.runPhase}
        initialDraft={model.initialPrompt}
        errorMessage={model.composerError}
        onSubmit={actions.sendText}
        onStop={actions.stopGeneration}
      />
    </View>
  )
}
