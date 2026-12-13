import type { ReactElement } from 'react'

import {
  ActionSheet,
  Add,
  ArrowDown,
  Audio,
  Button,
  Chat,
  Close,
  Image,
  SafeArea,
  ScrollView,
  Skeleton,
  Text,
  Textarea,
  View,
} from '@/shared/ui/shell'
import { Markdown } from '@/shared/ui/markdown/Markdown'

import '@/styles/shared/ui/chat-panel/index.scss'

import {
  CHAT_PANEL_COPY,
  CHAT_PANEL_SKELETON_ROWS,
  type ChatPanelMessage,
  type ChatPanelTouchEvent,
} from '../models/chat-panel.model'
import type { ChatPanelViewProps } from './chat-panel-view.model'

function renderBubbleContent(message: ChatPanelMessage): ReactElement {
  if (message.isThinking === true) {
    return (
      <Text className='chat-panel__thinking'>
        {CHAT_PANEL_COPY.thinking}
        <Text className='chat-panel__dot'>.</Text>
        <Text className='chat-panel__dot chat-panel__dot--2'>.</Text>
        <Text className='chat-panel__dot chat-panel__dot--3'>.</Text>
      </Text>
    )
  }
  if (message.role === 'assistant') {
    return (
      <>
        <Markdown
          isStreaming={message.isStreaming}
          text={message.text}
        />
        {message.isStreaming === true ? (
          <Text className='chat-panel__cursor'>{CHAT_PANEL_COPY.streamingCursor}</Text>
        ) : null}
      </>
    )
  }
  return (
    <Text className='chat-panel__text'>
      {message.text}
      {message.isStreaming === true ? (
        <Text className='chat-panel__cursor'>{CHAT_PANEL_COPY.streamingCursor}</Text>
      ) : null}
    </Text>
  )
}

export default function ChatPanelView({ model, actions }: ChatPanelViewProps): ReactElement {
  const rootClassName = model.className.length > 0 ? `chat-panel ${model.className}` : 'chat-panel'

  const renderVoiceFieldText = (): string => {
    if (!model.isVoiceRecording) {
      return CHAT_PANEL_COPY.holdToTalk
    }
    if (model.isVoiceCancelHint) {
      return CHAT_PANEL_COPY.voiceCancel
    }
    return `${CHAT_PANEL_COPY.voiceRelease} ${String(model.voiceElapsedSeconds)}s`
  }

  const renderFieldAction = (): ReactElement | null => {
    if (model.isRunning || model.isStopping) {
      return (
        <Button
          ariaLabel={CHAT_PANEL_COPY.stopAria}
          className='chat-panel__field-action'
          color='danger'
          size='small'
          onClick={actions.handlePrimaryAction}
        >
          {CHAT_PANEL_COPY.stopLabel}
        </Button>
      )
    }
    if (model.canSubmit) {
      return (
        <Button
          ariaLabel={CHAT_PANEL_COPY.sendAria}
          className='chat-panel__field-action'
          color='primary'
          loading={model.isSubmitting}
          size='small'
          onClick={actions.handlePrimaryAction}
        >
          {CHAT_PANEL_COPY.sendLabel}
        </Button>
      )
    }
    return null
  }

  const renderVoiceToggle = (): ReactElement => {
    if (model.composerMode === 'voice') {
      return (
        <Button
          ariaLabel={CHAT_PANEL_COPY.keyboardToggleAria}
          className='chat-panel__voice-toggle'
          disabled={!model.canUseTools}
          shape='round'
          variant='text'
          onClick={actions.handleToggleVoiceMode}
        >
          <Text className='chat-panel__voice-toggle-text'>键盘</Text>
        </Button>
      )
    }
    return (
      <Button
        ariaLabel={CHAT_PANEL_COPY.voiceToggleAria}
        className='chat-panel__voice-toggle'
        disabled={!model.canUseTools}
        icon={<Audio size={40} />}
        shape='round'
        variant='text'
        onClick={actions.handleToggleVoiceMode}
      />
    )
  }

  return (
    <View className={rootClassName}>
      <ScrollView
        className='chat-panel__scroll'
        enhanced
        scrollIntoView={model.scrollIntoView}
        scrollWithAnimation
        scrollY
        showScrollbar={false}
        onScroll={actions.handleScroll}
      >
        <View className='chat-panel__messages'>
          {model.notice}

          {model.isLoading && model.isEmpty ? (
            <View className='chat-panel__loading'>
              {CHAT_PANEL_SKELETON_ROWS.map((row) => (
                <View
                  key={row}
                  className='chat-panel__skeleton'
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
            <View className='chat-panel__empty'>{model.emptyContent}</View>
          ) : null}

          {!model.isEmpty
            ? model.messages.map((message, index) => {
                const previous = model.messages[index - 1]
                const isGrouped = previous?.role === message.role
                return (
                  <View
                    key={message.id}
                    className={`chat-panel__item${isGrouped ? ' chat-panel__item--grouped' : ''}`}
                  >
                    {message.dayLabel !== undefined && message.dayLabel.length > 0 ? (
                      <View className='chat-panel__day'>
                        <Text className='chat-panel__day-text'>{message.dayLabel}</Text>
                      </View>
                    ) : null}
                    <View
                      className={`chat-panel__row chat-panel__row--${message.role}`}
                      onLongPress={() => {
                        actions.handleMessageLongPress(message)
                      }}
                    >
                      {message.role === 'assistant' ? (
                        <View className='chat-panel__avatar'>
                          {message.showAvatar ? (
                            <Chat
                              color='#ffffff'
                              size={36}
                            />
                          ) : null}
                        </View>
                      ) : null}
                      <View className='chat-panel__body'>
                        <View
                          className={`chat-panel__bubble chat-panel__bubble--${message.role}${
                            message.isErrorState === true ? ' chat-panel__bubble--error' : ''
                          }`}
                        >
                          {renderBubbleContent(message)}
                          {message.timeLabel !== undefined && message.timeLabel.length > 0 ? (
                            <Text className='chat-panel__bubble-time'>{message.timeLabel}</Text>
                          ) : null}
                        </View>
                        {(message.stateLabel?.length ?? 0) > 0 ? (
                          <Text
                            className={`chat-panel__state${
                              message.isErrorState === true ? ' chat-panel__state--error' : ''
                            }`}
                          >
                            {message.stateLabel}
                          </Text>
                        ) : null}
                      </View>
                    </View>
                  </View>
                )
              })
            : null}

          {model.listFooter}

          <View
            key={model.scrollIntoView}
            id={model.scrollIntoView}
            className='chat-panel__anchor'
          />
        </View>
      </ScrollView>

      {model.showJumpToLatest ? (
        <View className='chat-panel__jump'>
          <Button
            className='chat-panel__jump-button'
            color='primary'
            icon={<ArrowDown size={26} />}
            shape='round'
            size='small'
            onClick={actions.jumpToLatest}
          >
            {CHAT_PANEL_COPY.jumpToLatest}
          </Button>
        </View>
      ) : null}

      {model.isToolPanelOpen && model.toolsPanel !== undefined ? (
        <View className='chat-panel__tools'>{model.toolsPanel}</View>
      ) : null}

      <View className='chat-panel__composer'>
        {model.contextBar}
        {model.attachments.length > 0 ? (
          <View className='chat-panel__attachments'>
            {model.attachments.map((attachment) => (
              <View
                key={attachment.id}
                className='chat-panel__attachment'
              >
                {attachment.thumbUrl !== undefined && attachment.thumbUrl.length > 0 ? (
                  <Image
                    className='chat-panel__attachment-thumb'
                    src={attachment.thumbUrl}
                  />
                ) : null}
                <Text className='chat-panel__attachment-label'>{attachment.label}</Text>
                <View
                  ariaLabel={CHAT_PANEL_COPY.removeAttachmentAria}
                  className='chat-panel__attachment-remove'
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
        <View className='chat-panel__bar'>
          {renderVoiceToggle()}
          {model.composerMode === 'voice' ? (
            <View
              className={`chat-panel__voice-field${
                model.isVoiceRecording ? ' chat-panel__voice-field--active' : ''
              }`}
              onTouchCancel={() => {
                actions.handleVoiceTouchCancel()
              }}
              onTouchEnd={() => {
                actions.handleVoiceTouchEnd()
              }}
              onTouchMove={(event) => {
                actions.handleVoiceTouchMove(event as ChatPanelTouchEvent)
              }}
              onTouchStart={(event) => {
                actions.handleVoiceTouchStart(event as ChatPanelTouchEvent)
              }}
            >
              <Text className='chat-panel__voice-field-text'>{renderVoiceFieldText()}</Text>
            </View>
          ) : (
            <View className='chat-panel__field'>
              <Textarea
                className='chat-panel__input'
                ariaLabel={CHAT_PANEL_COPY.inputPlaceholder}
                autoHeight
                cursorSpacing={24}
                maxlength={CHAT_PANEL_COPY.maxLength}
                placeholder={model.placeholder}
                showConfirmBar={false}
                value={model.draft}
                onChange={actions.handleInput}
              />
              {renderFieldAction()}
            </View>
          )}
          {model.hasToolPanel ? (
            <Button
              ariaLabel={CHAT_PANEL_COPY.toolAria}
              className='chat-panel__plus'
              disabled={!model.canUseTools}
              icon={<Add size={44} />}
              shape='round'
              variant='text'
              onClick={actions.handleToggleTools}
            />
          ) : null}
        </View>
        {model.shouldShowCount ? (
          <Text className='chat-panel__count'>{`${String(model.draft.length)}/${String(CHAT_PANEL_COPY.maxLength)}`}</Text>
        ) : null}
        {model.composerNotice !== undefined && model.composerNotice.length > 0 ? (
          <Text className='chat-panel__composer-notice'>{model.composerNotice}</Text>
        ) : null}
        {model.disclaimer !== undefined && model.disclaimer.length > 0 ? (
          <Text className='chat-panel__disclaimer'>{model.disclaimer}</Text>
        ) : null}
        <SafeArea position='bottom' />
      </View>

      {model.isVoiceRecording ? (
        <View className='chat-panel__voice-mask'>
          <View
            className={`chat-panel__voice-card${
              model.isVoiceCancelHint ? ' chat-panel__voice-card--cancel' : ''
            }`}
          >
            <Audio
              color={model.isVoiceCancelHint ? '#ffffff' : 'var(--app-primary)'}
              size={56}
            />
            <Text className='chat-panel__voice-time'>{`${String(model.voiceElapsedSeconds)}″`}</Text>
            <Text className='chat-panel__voice-hint'>
              {model.isVoiceCancelHint ? CHAT_PANEL_COPY.voiceCancel : '上滑取消'}
            </Text>
          </View>
        </View>
      ) : null}

      <ActionSheet
        actions={[...model.toolSheetActions]}
        cancelText={CHAT_PANEL_COPY.cancel}
        description={CHAT_PANEL_COPY.toolSheetTitle}
        open={model.isToolSheetOpen}
        safeArea='bottom'
        onClose={actions.handleToolSheetClose}
        onSelect={actions.handleToolActionSelect}
      />
      <ActionSheet
        actions={[...model.messageSheetActions]}
        cancelText={CHAT_PANEL_COPY.cancel}
        description={CHAT_PANEL_COPY.messageSheetTitle}
        open={model.isMessageSheetOpen}
        safeArea='bottom'
        onClose={actions.handleMessageSheetClose}
        onSelect={actions.handleMessageActionSelect}
      />
    </View>
  )
}
