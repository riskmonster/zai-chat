import type { ReactElement } from 'react'

import {
  ActionSheet,
  Add,
  Audio,
  Button,
  Close,
  Image,
  SafeArea,
  Text,
  Textarea,
  View,
} from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/composer.scss'

import { CHAT_COMPOSER_COPY, type ChatTouchEvent } from '../../models/chat-composer.model'

import type { ChatComposerViewProps } from './chat-composer-view.model'

export default function ChatComposerView({ model, actions }: ChatComposerViewProps): ReactElement {
  const renderVoiceFieldText = (): string => {
    if (!model.isVoiceRecording) {
      return CHAT_COMPOSER_COPY.holdToTalk
    }
    if (model.isVoiceCancelHint) {
      return CHAT_COMPOSER_COPY.voiceCancel
    }
    return `${CHAT_COMPOSER_COPY.voiceRelease} ${String(model.voiceElapsedSeconds)}s`
  }

  const renderPrimaryAction = (): ReactElement | null => {
    if (model.composerMode !== 'text') {
      return null
    }
    if (model.isRunning || model.isStopping) {
      return (
        <Button
          ariaLabel={CHAT_COMPOSER_COPY.stopAria}
          className='chat-composer__action'
          color='danger'
          size='small'
          onClick={actions.handlePrimaryAction}
        >
          {CHAT_COMPOSER_COPY.stopLabel}
        </Button>
      )
    }
    if (model.canSubmit) {
      return (
        <Button
          ariaLabel={CHAT_COMPOSER_COPY.sendAria}
          className='chat-composer__action'
          color='primary'
          loading={model.isSubmitting}
          size='small'
          onClick={actions.handlePrimaryAction}
        >
          {CHAT_COMPOSER_COPY.sendLabel}
        </Button>
      )
    }
    return null
  }

  const renderVoiceToggle = (): ReactElement => {
    if (model.composerMode === 'voice') {
      return (
        <Button
          ariaLabel={CHAT_COMPOSER_COPY.keyboardToggleAria}
          className='chat-composer__icon-button'
          disabled={!model.canUseTools}
          shape='round'
          variant='text'
          onClick={actions.handleToggleVoiceMode}
        >
          <Text className='chat-composer__voice-toggle-text'>键盘</Text>
        </Button>
      )
    }
    return (
      <Button
        ariaLabel={CHAT_COMPOSER_COPY.voiceToggleAria}
        className='chat-composer__icon-button'
        disabled={!model.canUseTools}
        icon={<Audio size={40} />}
        shape='round'
        variant='text'
        onClick={actions.handleToggleVoiceMode}
      />
    )
  }

  return (
    <View className='chat-composer'>
      {model.contextBar}
      {model.attachments.length > 0 ? (
        <View className='chat-composer__attachments'>
          {model.attachments.map((attachment) => (
            <View
              key={attachment.id}
              className='chat-composer__attachment'
            >
              {attachment.thumbUrl !== undefined && attachment.thumbUrl.length > 0 ? (
                <Image
                  className='chat-composer__attachment-thumb'
                  src={attachment.thumbUrl}
                />
              ) : null}
              <Text className='chat-composer__attachment-label'>{attachment.label}</Text>
              <View
                ariaLabel={CHAT_COMPOSER_COPY.removeAttachmentAria}
                className='chat-composer__attachment-remove'
                onClick={() => {
                  actions.handleRemoveAttachment(attachment.id)
                }}
              >
                <Close size={20} />
              </View>
            </View>
          ))}
        </View>
      ) : null}

      {model.isToolPanelOpen && model.toolsPanel !== undefined ? (
        <View className='chat-composer__tools'>{model.toolsPanel}</View>
      ) : null}

      <View className='chat-composer__bar'>
        {renderVoiceToggle()}
        {model.composerMode === 'voice' ? (
          <View
            className={`chat-composer__voice-field${
              model.isVoiceRecording ? ' chat-composer__voice-field--active' : ''
            }`}
            onTouchCancel={() => {
              actions.handleVoiceTouchCancel()
            }}
            onTouchEnd={() => {
              actions.handleVoiceTouchEnd()
            }}
            onTouchMove={(event) => {
              actions.handleVoiceTouchMove(event as ChatTouchEvent)
            }}
            onTouchStart={(event) => {
              actions.handleVoiceTouchStart(event as ChatTouchEvent)
            }}
          >
            <Text className='chat-composer__voice-field-text'>{renderVoiceFieldText()}</Text>
          </View>
        ) : (
          <View className='chat-composer__field'>
            <Textarea
              className='chat-composer__input'
              ariaLabel={CHAT_COMPOSER_COPY.inputPlaceholder}
              autoHeight
              cursorSpacing={24}
              maxlength={CHAT_COMPOSER_COPY.maxLength}
              placeholder={model.placeholder}
              showConfirmBar={false}
              value={model.draft}
              onChange={actions.handleInput}
            />
          </View>
        )}
        {model.hasToolPanel ? (
          <Button
            ariaLabel={CHAT_COMPOSER_COPY.toolAria}
            className='chat-composer__icon-button'
            disabled={!model.canUseTools}
            icon={<Add size={44} />}
            shape='round'
            variant='text'
            onClick={actions.handleToggleTools}
          />
        ) : null}
        {renderPrimaryAction()}
      </View>

      {model.shouldShowCount ? (
        <Text className='chat-composer__count'>{`${String(model.draft.length)}/${String(CHAT_COMPOSER_COPY.maxLength)}`}</Text>
      ) : null}
      {model.composerNotice !== undefined && model.composerNotice.length > 0 ? (
        <Text className='chat-composer__notice'>{model.composerNotice}</Text>
      ) : null}
      {model.disclaimer !== undefined && model.disclaimer.length > 0 ? (
        <Text className='chat-composer__disclaimer'>{model.disclaimer}</Text>
      ) : null}
      <SafeArea position='bottom' />

      {model.isVoiceRecording ? (
        <View className='chat-composer__voice-mask'>
          <View
            className={`chat-composer__voice-card${
              model.isVoiceCancelHint ? ' chat-composer__voice-card--cancel' : ''
            }`}
          >
            <Audio
              color={model.isVoiceCancelHint ? '#ffffff' : 'var(--app-primary)'}
              size={56}
            />
            <Text className='chat-composer__voice-time'>{`${String(model.voiceElapsedSeconds)}″`}</Text>
            <Text className='chat-composer__voice-hint'>
              {model.isVoiceCancelHint ? CHAT_COMPOSER_COPY.voiceCancel : '上滑取消'}
            </Text>
          </View>
        </View>
      ) : null}

      <ActionSheet
        actions={[...model.toolSheetActions]}
        cancelText={CHAT_COMPOSER_COPY.cancel}
        description={CHAT_COMPOSER_COPY.toolSheetTitle}
        open={model.isToolSheetOpen}
        safeArea='bottom'
        onClose={actions.handleToolSheetClose}
        onSelect={actions.handleToolActionSelect}
      />
    </View>
  )
}
