import type { ReactElement } from 'react'

import { Button, Chat, Description, Empty, Photograph, Text, View } from '@/shared/ui/shell'
import { ChatPanel } from '@/shared/ui/chat-panel/ChatPanel'

import { CHAT_STARTERS } from '../models/chat-starters'

import { CHAT_DETAIL_PAGE_COPY } from '../models/chat-detail-page.model'
import type { ChatDetailViewProps } from './chat-detail-view.model'

export default function ChatDetailView({ model, actions }: ChatDetailViewProps): ReactElement {
  const isIdle = model.panelRunState === 'idle'

  const toolsPanel = (
    <View className='chat-detail-tools'>
      <View
        className='chat-detail-tools__item'
        onClick={actions.pickAlbumFile}
      >
        <View className='chat-detail-tools__icon'>
          <Photograph
            color='var(--app-primary)'
            size={44}
          />
        </View>
        <Text className='chat-detail-tools__label'>{CHAT_DETAIL_PAGE_COPY.albumAction}</Text>
      </View>
      <View
        className='chat-detail-tools__item'
        onClick={actions.pickChatRecord}
      >
        <View className='chat-detail-tools__icon'>
          <Description
            color='var(--app-primary)'
            size={44}
          />
        </View>
        <Text className='chat-detail-tools__label'>{CHAT_DETAIL_PAGE_COPY.chatRecordAction}</Text>
      </View>
    </View>
  )

  const notice =
    model.messageError !== null && model.messageError.length > 0 ? (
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
    ) : null

  const listFooter = model.shouldShowRunRetry ? (
    <View className='chat-detail-retry'>
      <Text className='chat-detail-retry__copy'>
        {model.runError ?? CHAT_DETAIL_PAGE_COPY.retryFallback}
      </Text>
      <Button
        className='chat-detail-retry__button'
        variant='text'
        size='small'
        onClick={actions.retryGeneration}
      >
        {CHAT_DETAIL_PAGE_COPY.retry}
      </Button>
    </View>
  ) : null

  const isSendErrorEmpty = model.messages.length === 0 && model.runPhase === 'failed'

  const emptyContent = isSendErrorEmpty ? (
    <Empty className='chat-detail-empty-error'>
      <Empty.Image src='error' />
      <Empty.Description>
        <Text className='chat-detail-empty-error__title'>
          {model.runError ?? CHAT_DETAIL_PAGE_COPY.sendErrorFallback}
        </Text>
        <Text className='chat-detail-empty-error__hint'>{CHAT_DETAIL_PAGE_COPY.sendErrorHint}</Text>
      </Empty.Description>
    </Empty>
  ) : (
    <View className='chat-detail-welcome'>
      <View className='chat-detail-welcome__mark'>
        <Chat
          color='#ffffff'
          size={44}
        />
      </View>
      <Text className='chat-detail-welcome__title'>{CHAT_DETAIL_PAGE_COPY.welcomeTitle}</Text>
      <Text className='chat-detail-welcome__copy'>{CHAT_DETAIL_PAGE_COPY.welcomeDescription}</Text>
      <View className='chat-detail-welcome__starters'>
        {CHAT_STARTERS.map((prompt) => (
          <Button
            key={prompt}
            block
            className='chat-detail-welcome__starter'
            disabled={!isIdle}
            shape='round'
            variant='outlined'
            onClick={() => {
              actions.sendSuggestedText(prompt)
            }}
          >
            {prompt}
          </Button>
        ))}
      </View>
    </View>
  )

  return (
    <View className='chat-detail-page'>
      <ChatPanel
        key={model.sessionKey}
        className='chat-detail-panel'
        attachments={model.panelAttachments}
        composerNotice={model.composerNotice}
        disclaimer={CHAT_DETAIL_PAGE_COPY.disclaimer}
        emptyContent={emptyContent}
        initialDraft={model.initialPrompt}
        isLoading={model.messagePhase === 'loading'}
        listFooter={listFooter}
        messages={model.panelMessages}
        notice={notice}
        placeholder={model.composerPlaceholder}
        resolveMessageActions={actions.resolveMessageActions}
        runState={model.panelRunState}
        toolsPanel={toolsPanel}
        onMessageAction={actions.handleMessageAction}
        onRemoveAttachment={actions.removePanelAttachment}
        onStop={actions.stopGeneration}
        onSubmit={actions.submitPanelText}
        onVoiceSubmit={actions.handleVoiceSubmit}
      />
    </View>
  )
}
