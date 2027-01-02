import type {
  ChatComposerMode,
  ChatInputEvent,
  ChatRunState,
  ChatTouchEvent,
  ChatVoiceMessage,
} from '../../models/chat-composer.model'

export interface ChatComposerProps {
  runState?: ChatRunState | undefined
  placeholder?: string | undefined
  /** 外部草稿注入：seq 变化时把 text 写入输入框（引导步骤点击、路由预填等场景） */
  draftSeed?: { text: string; seq: number } | undefined
  /** 外部聚焦请求：seq 变化时聚焦输入框（引导 CTA 等场景） */
  focusSeed?: { seq: number } | undefined
  /** 输入栏下方的错误/提示文案 */
  composerNotice?: string | undefined
  /** 禁用语音切换：仅保留文本输入与发送/停止 */
  isVoiceDisabled?: boolean | undefined
  onVoiceSubmit?: ((voice: ChatVoiceMessage) => void) | undefined
  onSubmit: (text: string) => boolean | undefined | Promise<boolean | undefined>
  onStop?: (() => void) | undefined
}

export interface ChatComposerModel {
  draft: string
  placeholder: string
  isRunning: boolean
  isStopping: boolean
  isSubmitting: boolean
  canUseTools: boolean
  canSubmit: boolean
  shouldShowCount: boolean
  composerNotice: string | undefined
  hasVoiceToggle: boolean
  composerMode: ChatComposerMode
  isInputFocused: boolean
  isVoiceRecording: boolean
  isVoiceCancelHint: boolean
  voiceElapsedSeconds: number
}

export interface ChatComposerActions {
  handleInput: (event: ChatInputEvent) => void
  handleInputBlur: () => void
  handlePrimaryAction: () => void
  handleToggleVoiceMode: () => void
  handleVoiceTouchStart: (event: ChatTouchEvent) => void
  handleVoiceTouchMove: (event: ChatTouchEvent) => void
  handleVoiceTouchEnd: () => void
  handleVoiceTouchCancel: () => void
}

export interface ChatComposerController {
  model: ChatComposerModel
  actions: ChatComposerActions
}
