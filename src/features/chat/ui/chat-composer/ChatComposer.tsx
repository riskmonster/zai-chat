import type { ReactElement } from 'react'

import {
  ActionSheet,
  Add,
  ArrowUp,
  Audio,
  Button,
  Photograph,
  SafeArea,
  ScrollView,
  StopCircle,
  Tag,
  Text,
  Textarea,
  View,
} from '@/shared/ui/shell'

import type { ChatComposerProps } from './ChatComposer.model'
import { useChatComposer } from './useChatComposer'
import ChatSkillRail from '../chat-skill-rail/ChatSkillRail'

import './chat-composer.scss'

export default function ChatComposer(props: ChatComposerProps): ReactElement {
  const { errorMessage } = props
  const {
    draft,
    placeholder,
    selectedSkillId,
    selectedSkill,
    skillSuggestions,
    toolActions,
    isToolSheetOpen,
    isRunning,
    isStopping,
    isSubmitting,
    canUseTools,
    canSubmit,
    shouldShowCount,
    primaryLabel,
    handleInput,
    handlePrimaryAction,
    handleSelectSkill,
    handleSelectSuggestion,
    handleOpenToolSheet,
    handleToolSheetClose,
    handleToolAction,
  } = useChatComposer(props)

  return (
    <View className='chat-composer'>
      <ChatSkillRail
        selectedSkillId={selectedSkillId}
        disabled={!canUseTools}
        onSelect={handleSelectSkill}
      />

      {selectedSkill !== null ? (
        <View className='chat-composer-skill-context'>
          <Tag
            className='chat-composer-skill-context__label'
            color='primary'
            size='small'
            variant='outlined'
          >
            {`${selectedSkill.shortLabel} · ${selectedSkill.name}`}
          </Tag>
          <ScrollView
            className='chat-composer-suggestions'
            scrollX
            showScrollbar={false}
          >
            <View className='chat-composer-suggestions__track'>
              {skillSuggestions.map((suggestion) => (
                <Button
                  key={suggestion}
                  className='chat-composer-suggestion'
                  disabled={!canUseTools}
                  shape='round'
                  size='mini'
                  variant='outlined'
                  onClick={() => {
                    handleSelectSuggestion(suggestion)
                  }}
                >
                  {suggestion}
                </Button>
              ))}
            </View>
          </ScrollView>
        </View>
      ) : null}

      <View className='chat-composer__surface'>
        <Textarea
          className='chat-composer-input'
          ariaLabel='输入消息'
          value={draft}
          maxlength={2000}
          autoHeight
          cursorSpacing={24}
          showConfirmBar={false}
          placeholder={placeholder}
          onChange={handleInput}
        />
        <View className='chat-composer-footer'>
          <View className='chat-composer-tools'>
            <Button
              ariaLabel='语音输入'
              className='chat-composer-tool'
              disabled={!canUseTools}
              icon={<Audio size={28} />}
              shape='round'
              size='mini'
              variant='text'
              onClick={handleOpenToolSheet}
            />
            <Button
              ariaLabel='拍摄照片'
              className='chat-composer-tool'
              disabled={!canUseTools}
              icon={<Photograph size={28} />}
              shape='round'
              size='mini'
              variant='text'
              onClick={handleOpenToolSheet}
            />
            <Button
              ariaLabel='添加附件'
              className='chat-composer-tool'
              disabled={!canUseTools}
              icon={<Add size={28} />}
              shape='round'
              size='mini'
              variant='text'
              onClick={handleOpenToolSheet}
            />
          </View>
          {shouldShowCount ? (
            <Text className='chat-composer-count'>{draft.length}/2000</Text>
          ) : null}
          <Button
            ariaLabel={primaryLabel}
            className='chat-composer-send'
            color={isRunning || isStopping ? 'danger' : 'primary'}
            disabled={!isRunning && !canSubmit}
            icon={isRunning || isStopping ? <StopCircle size={30} /> : <ArrowUp size={30} />}
            loading={isSubmitting}
            shape='round'
            size='small'
            onClick={handlePrimaryAction}
          />
        </View>
      </View>
      {errorMessage !== undefined && errorMessage.length > 0 ? (
        <Text className='chat-composer-error'>{errorMessage}</Text>
      ) : null}

      <Text className='chat-composer-disclaimer'>内容由 AI 生成，请核对重要信息</Text>
      <SafeArea position='bottom' />

      <ActionSheet
        cancelText='取消'
        description='选择输入方式'
        open={isToolSheetOpen}
        actions={[...toolActions]}
        safeArea='bottom'
        onClose={handleToolSheetClose}
        onSelect={(action) => {
          handleToolAction(typeof action.value === 'string' ? action.value : undefined)
        }}
      />
    </View>
  )
}
