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
  initialDraft?: string | undefined
  /** 输入栏下方的错误/提示文案 */
  composerNotice?: string | undefined
  /** 极简模式：隐藏语音切换，仅保留文本输入与发送/停止 */
  isMinimal?: boolean | undefined
  /** 提供时展示文档选择入口（文件选择/上传由业务层实现） */
  onPickDocument?: (() => void) | undefined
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
  hasDocumentPicker: boolean
  composerMode: ChatComposerMode
  isVoiceRecording: boolean
  isVoiceCancelHint: boolean
  voiceElapsedSeconds: number
}

export interface ChatComposerActions {
  handleInput: (event: ChatInputEvent) => void
  handlePickDocument: () => void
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
