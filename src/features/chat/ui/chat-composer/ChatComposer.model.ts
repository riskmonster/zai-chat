import type { ChatRunPhase } from '../../model/chat-types'
import type { ChatSkill, ChatSkillId } from '../../model/chat-skills'

export interface ChatComposerProps {
  status: ChatRunPhase
  initialDraft?: string | undefined
  errorMessage?: string | undefined
  onSubmit: (text: string, skillId: ChatSkillId | null) => Promise<boolean> | boolean
  onStop: () => void
}

export interface ChatComposerInputEvent {
  detail: {
    value: string
  }
}

export interface ChatComposerState {
  draft: string
  placeholder: string
  selectedSkillId: ChatSkillId | null
  selectedSkill: ChatSkill | null
  skillSuggestions: readonly string[]
  toolActions: readonly ChatComposerToolAction[]
  isToolSheetOpen: boolean
  isRunning: boolean
  isStopping: boolean
  isSubmitting: boolean
  canUseTools: boolean
  canSubmit: boolean
  shouldShowCount: boolean
  primaryLabel: string
}

interface ChatComposerActions {
  handleInput: (event: ChatComposerInputEvent) => void
  handlePrimaryAction: () => void
  handleSelectSkill: (skillId: ChatSkillId) => void
  handleSelectSuggestion: (text: string) => void
  handleOpenToolSheet: () => void
  handleToolSheetClose: () => void
  handleToolAction: (value: string | undefined) => void
}

export type ChatComposerController = ChatComposerState & ChatComposerActions

export const CHAT_COMPOSER_COUNT_THRESHOLD = 1800
export const CHAT_COMPOSER_DEFAULT_PLACEHOLDER = '输入消息'
export const CHAT_COMPOSER_TOOL_ACTIONS = [
  {
    name: '相册图片',
    subname: '图片理解将在技能 API 接入后开放',
    value: 'album',
  },
  {
    name: '拍摄照片',
    subname: '拍照识别将在技能 API 接入后开放',
    value: 'camera',
  },
  {
    name: '文件资料',
    subname: '文件分析将在技能 API 接入后开放',
    value: 'file',
  },
  {
    name: '语音输入',
    subname: '语音转文字将在技能 API 接入后开放',
    value: 'voice',
  },
] as const

interface ChatComposerToolAction {
  name: string
  subname: string
  value: string
}

export function getChatComposerLabels(
  status: ChatRunPhase,
  waitingForSubmit: boolean,
): Pick<ChatComposerState, 'isRunning' | 'isStopping' | 'isSubmitting' | 'primaryLabel'> {
  const isRunning = status === 'queued' || status === 'streaming'
  const isStopping = status === 'stopping'
  const isSubmitting = waitingForSubmit || status === 'submitting'

  let primaryLabel = '发送'
  if (isRunning) {
    primaryLabel = '停止'
  } else if (isStopping) {
    primaryLabel = '停止中'
  } else if (isSubmitting) {
    primaryLabel = '发送中'
  }

  return {
    isRunning,
    isStopping,
    isSubmitting,
    primaryLabel,
  }
}
