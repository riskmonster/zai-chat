import Taro from '@tarojs/taro'
import { useRef, useState } from 'react'

import {
  CHAT_COMPOSER_DEFAULT_PLACEHOLDER,
  CHAT_COMPOSER_TOOL_ACTIONS,
  CHAT_COMPOSER_COUNT_THRESHOLD,
  getChatComposerLabels,
  type ChatComposerController,
  type ChatComposerInputEvent,
  type ChatComposerProps,
} from './ChatComposer.model'
import { findChatSkill, type ChatSkillId } from '../../model/chat-skills'

export function useChatComposer({
  status,
  initialDraft = '',
  onSubmit,
  onStop,
}: ChatComposerProps): ChatComposerController {
  const [draft, setDraft] = useState(initialDraft)
  const [selectedSkillId, setSelectedSkillId] = useState<ChatSkillId | null>(null)
  const [isWaitingForSubmit, setIsWaitingForSubmit] = useState(false)
  const [isToolSheetOpen, setIsToolSheetOpen] = useState(false)
  const submittingRef = useRef(false)
  const labels = getChatComposerLabels(status, isWaitingForSubmit)
  const selectedSkill = findChatSkill(selectedSkillId)
  const canUseTools = !labels.isRunning && !labels.isStopping && !labels.isSubmitting
  const canSubmit = canUseTools && draft.trim().length > 0

  const showToolUnavailable = (toolName: string) => {
    void Taro.showToast({
      title: `${toolName}能力将在后续 API 接入后开放`,
      icon: 'none',
    })
  }

  const provideHapticFeedback = () => {
    void Promise.resolve(Taro.vibrateShort({ type: 'light' })).catch(() => undefined)
  }

  const submit = async () => {
    if (submittingRef.current || !canSubmit) {
      return
    }

    const content = draft.trim()
    submittingRef.current = true
    setIsWaitingForSubmit(true)
    try {
      const didAccept = await onSubmit(content, selectedSkillId)
      if (didAccept) {
        setDraft('')
      }
    } finally {
      submittingRef.current = false
      setIsWaitingForSubmit(false)
    }
  }

  const handleInput = (event: ChatComposerInputEvent) => {
    setDraft(event.detail.value)
  }

  const handlePrimaryAction = () => {
    if (labels.isRunning) {
      onStop()
      return
    }
    void submit()
  }

  const handleSelectSkill = (skillId: ChatSkillId) => {
    if (!canUseTools) {
      void Taro.showToast({
        title: '当前正在生成，请先停止',
        icon: 'none',
      })
      return
    }
    setSelectedSkillId((current) => (current === skillId ? null : skillId))
    provideHapticFeedback()
  }

  const handleSelectSuggestion = (text: string) => {
    if (canUseTools) {
      setDraft(text)
    }
  }

  const handleOpenToolSheet = () => {
    if (!canUseTools) {
      void Taro.showToast({
        title: '当前正在生成，请先停止',
        icon: 'none',
      })
      return
    }
    setIsToolSheetOpen(true)
  }

  const handleToolSheetClose = () => {
    setIsToolSheetOpen(false)
  }

  const handleToolAction = (value: string | undefined) => {
    setIsToolSheetOpen(false)
    if (value === undefined) {
      return
    }
    const action = CHAT_COMPOSER_TOOL_ACTIONS.find((item) => item.value === value)
    showToolUnavailable(action?.name ?? '该')
  }

  return {
    draft,
    ...labels,
    placeholder: selectedSkill?.placeholder ?? CHAT_COMPOSER_DEFAULT_PLACEHOLDER,
    selectedSkillId,
    selectedSkill,
    skillSuggestions: selectedSkill?.suggestions ?? [],
    toolActions: CHAT_COMPOSER_TOOL_ACTIONS,
    isToolSheetOpen,
    canUseTools,
    canSubmit,
    shouldShowCount: draft.length >= CHAT_COMPOSER_COUNT_THRESHOLD,
    handleInput,
    handlePrimaryAction,
    handleSelectSkill,
    handleSelectSuggestion,
    handleOpenToolSheet,
    handleToolSheetClose,
    handleToolAction,
  }
}
