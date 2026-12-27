import type { ReactElement } from 'react'

import { Button, Chat as ChatIcon, Description, Empty, Text, View } from '@/shared/ui/shell'
import { Chat } from '@/shared/ui/chat/Chat'
import { ChatEntryGuide } from '@/shared/ui/chat/entry-guide/ChatEntryGuide'
import type { ChatMessage } from '@/shared/ui/chat/models/chat-message.model'

import { CHAT_DETAIL_PAGE_COPY } from '../models/chat-detail-page.model'
import TranslationJobPanelView from './translation-job-panel-view'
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

  const renderJobPanel = (job: {
    jobId: string
    panel: Parameters<typeof TranslationJobPanelView>[0]['model']
  }): ReactElement => (
    <TranslationJobPanelView
      key={job.jobId}
      model={job.panel}
      actions={{
        onDismiss: () => {
          actions.dismissTranslationJob(job.jobId)
        },
        onTogglePage: (pageNo) => {
          actions.toggleTranslationJobPage(job.jobId, pageNo)
        },
        onCancel: () => {
          actions.cancelTranslationJob(job.jobId)
        },
        onDownload: () => {
          actions.downloadTranslationJob(job.jobId)
        },
      }}
    />
  )

  const renderMessageExtra = (message: ChatMessage): ReactElement | null => {
    const extra = model.messageExtras[message.id]
    if (extra === undefined) {
      return null
    }
    return <>{extra.jobs.map(renderJobPanel)}</>
  }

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
    // 技能入口：渲染后端下发的打招呼引导（问答步骤 + 能力 + 语料目录）
    if (model.isSkillEntry) {
      return (
        <ChatEntryGuide
          catalog={model.corpusCatalog}
          greeting={model.entryGreeting}
          onStepPress={actions.pressGuideStep}
        />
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

  const listHeader = (
    <View className='chat-detail-toolbar'>
      <Button
        className='chat-detail-toolbar__translate'
        disabled={model.isDocumentTranslating}
        icon={<Description size={30} />}
        loading={model.isDocumentTranslating}
        size='small'
        variant='text'
        onClick={actions.handleTranslateDocument}
      >
        {CHAT_DETAIL_PAGE_COPY.translateDocument}
      </Button>
    </View>
  )

  const listFooter =
    retryFooter !== null || model.translationJobPanels.length > 0 ? (
      <>
        {retryFooter}
        {model.translationJobPanels.map(renderJobPanel)}
      </>
    ) : null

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
        listFooter={listFooter}
        listHeader={listHeader}
        messages={model.chatMessages}
        notice={notice}
        placeholder={model.composerPlaceholder}
        renderMessageExtra={renderMessageExtra}
        resolveMessageActions={actions.resolveMessageActions}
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
