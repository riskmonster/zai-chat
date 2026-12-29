import type { ReactElement } from 'react'

import {
  Button,
  Chat as ChatIcon,
  Empty,
  Text,
  Tour,
  View,
  type TourPlacement,
  type TourStep,
} from '@/shared/ui/shell'
import { Chat } from '@/shared/ui/chat/Chat'
import { ChatForm } from '@/shared/ui/chat/form/ChatForm'
import { SuggestionChips } from '@/shared/ui/chat/suggestion-chips/SuggestionChips'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'

import {
  CHAT_DETAIL_PAGE_COPY,
  isChatRunBusy,
  type ChatSkillTourStep,
} from '../models/chat-detail-page.model'
import type { ChatDetailViewProps } from './chat-detail-view.model'

const TOUR_PLACEMENTS: ReadonlySet<string> = new Set([
  'top',
  'top-start',
  'top-end',
  'bottom',
  'bottom-start',
  'bottom-end',
  'left',
  'left-start',
  'left-end',
  'right',
  'right-start',
  'right-end',
])

function toTourPlacement(raw: string): TourPlacement | undefined {
  return TOUR_PLACEMENTS.has(raw) ? (raw as TourPlacement) : undefined
}

function toTourSteps(steps: readonly ChatSkillTourStep[]): TourStep[] {
  return steps.map((step) => {
    const placement = toTourPlacement(step.placement)
    return {
      target: step.target,
      content: step.content,
      ...(placement !== undefined ? { placement } : {}),
    }
  })
}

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
    // 技能入口：优先渲染入口表单（collect 步 FormResult）；加载中留白，
    // 无入口表单的技能回退欢迎态
    if (model.isSkillEntry) {
      if (model.isEntryFormLoading) {
        return null
      }
      if (model.entryForm !== undefined) {
        return (
          <ChatForm
            form={model.entryForm}
            resolveFormOptions={actions.resolveFormOptions}
            onSubmit={(values) => {
              actions.handleEntryFormSubmit(values)
            }}
          />
        )
      }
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
        composerNotice={model.composerNotice}
        draftSeed={model.draftSeed}
        emptyContent={emptyContent}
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
      {model.isSkillTourOpen && model.skillTourSteps.length > 0 ? (
        <Tour
          closeOnOverlayClick
          lock={false}
          list={toTourSteps(model.skillTourSteps)}
          open={model.isSkillTourOpen}
          onClose={actions.closeSkillTour}
        />
      ) : null}
    </View>
  )
}
