import type { ReactElement } from 'react'

import { Button, Chat as ChatIcon, Empty, ScrollView, Text, View } from '@/shared/ui/shell'
import { Chat } from '@/shared/ui/chat/Chat'
import { ChatGuide } from '@/shared/ui/chat/guide/ChatGuide'
import { ChatRender } from '@/shared/ui/chat/blocks/ChatRender'
import { SuggestionChips } from '@/shared/ui/chat/suggestion-chips/SuggestionChips'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'

import { CHAT_DETAIL_PAGE_COPY, isChatRunBusy } from '../models/chat-detail-page.model'
import type { ChatDetailViewProps } from './chat-detail-view.model'

export default function ChatDetailView({ model, actions }: ChatDetailViewProps): ReactElement {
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

  const retryFooter = model.shouldShowRunRetry ? (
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

  // 空态入口面板：消息区与输入栏之间的独立滚动区，承载首进引导与入口表单；
  // 面板接管空态后，欢迎/错误兜底由列表 emptyContent 继续负责非面板场景。
  const hasEntryPanel =
    model.isSkillEntry &&
    model.messages.length === 0 &&
    !isSendErrorEmpty &&
    model.messagePhase !== 'loading' &&
    (model.entryGuide !== undefined || model.isEntryFormLoading || model.entryForm !== undefined)

  const entryContent = hasEntryPanel ? (
    <ScrollView
      className='chat-entry__scroll'
      enhanced
      scrollIntoView={model.entryScrollIntoView ?? ''}
      scrollY
      showScrollbar={false}
    >
      <View className='chat-entry__body'>
        {model.entryGuide !== undefined ? (
          <ChatGuide
            guide={model.entryGuide}
            onStart={actions.handleGuideStart}
          />
        ) : null}
        {model.entryForm !== undefined ? (
          <View
            className='chat-entry__form'
            id={model.entryScrollIntoView ?? 'chat-entry-form'}
          >
            <ChatRender
              context={{
                onFormSubmit: (values) => {
                  actions.handleEntryFormSubmit(values)
                },
                resolveFormOptions: actions.resolveFormOptions,
              }}
              render={{
                kind: 'form',
                ...(model.entryForm.title !== undefined ? { title: model.entryForm.title } : {}),
                ...(model.entryForm.submitLabel !== undefined
                  ? { submitLabel: model.entryForm.submitLabel }
                  : {}),
                fields: model.entryForm.fields,
              }}
            />
          </View>
        ) : null}
      </View>
    </ScrollView>
  ) : undefined

  const renderEmptyContent = (): ReactElement | null => {
    if (isSendErrorEmpty) {
      return (
        <Empty className='chat-detail-empty-error'>
          <Empty.Image src='error' />
          <Empty.Description>
            <Text className='chat-detail-empty-error__title'>
              {model.runError ?? CHAT_DETAIL_PAGE_COPY.sendErrorFallback}
            </Text>
            <Text className='chat-detail-empty-error__hint'>
              {CHAT_DETAIL_PAGE_COPY.sendErrorHint}
            </Text>
          </Empty.Description>
        </Empty>
      )
    }
    return (
      <View className='chat-detail-welcome'>
        <View className='chat-detail-welcome__mark'>
          <ChatIcon
            color='#ffffff'
            size={44}
          />
        </View>
      </View>
    )
  }

  const emptyContent = renderEmptyContent()
  const isRunBusy = isChatRunBusy(model.runPhase)
  const lastAssistantId = [...model.chatMessages]
    .reverse()
    .find((item) => item.role === 'assistant')?.id

  // 答后建议 chips：仅最后一条 assistant 消息展示，点击即发送
  const renderMessageExtra = (message: ChatMessage): ReactElement | null => {
    if (
      message.id !== lastAssistantId ||
      message.role !== 'assistant' ||
      message.suggestions === undefined ||
      message.suggestions.length === 0 ||
      message.isStreaming === true ||
      message.isThinking === true
    ) {
      return null
    }
    return (
      <SuggestionChips
        disabled={isRunBusy}
        suggestions={message.suggestions}
        onPress={(suggestion) => {
          void actions.submitChatText(suggestion)
        }}
      />
    )
  }

  return (
    <View className='chat-detail-page'>
      <Chat
        key={model.sessionKey}
        className='chat-detail-panel'
        composerFocusSeed={model.composerFocusSeed}
        composerNotice={model.composerNotice}
        draftSeed={model.draftSeed}
        emptyContent={emptyContent}
        entryContent={entryContent}
        isLoading={model.messagePhase === 'loading'}
        isVoiceDisabled={model.isSkillEntry}
        listFooter={retryFooter}
        messages={model.chatMessages}
        notice={notice}
        placeholder={model.composerPlaceholder}
        renderMessageExtra={renderMessageExtra}
        resolveMessageActions={actions.resolveMessageActions}
        resolveFormOptions={actions.resolveFormOptions}
        runState={model.chatRunState}
        onFormSubmit={actions.handleFormSubmit}
        onMessageAction={actions.handleMessageAction}
        onStop={actions.stopGeneration}
        onSubmit={actions.submitChatText}
        onVoiceSubmit={actions.handleVoiceSubmit}
      />
    </View>
  )
}
