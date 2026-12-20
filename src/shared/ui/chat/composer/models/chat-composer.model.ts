import type {
  ChatComposerAttachment,
  ChatComposerMode,
  ChatInputEvent,
  ChatRunState,
  ChatTouchEvent,
  ChatVoiceMessage,
} from '../../models/chat-composer.model'

export type { ChatComposerAttachment } from '../../models/chat-composer.model'

export interface ChatComposerProps {
  runState?: ChatRunState | undefined
  placeholder?: string | undefined
  initialDraft?: string | undefined
  /** 输入栏下方的错误/提示文案 */
  composerNotice?: string | undefined
  /** 极简模式：隐藏语音切换，仅保留文本输入与发送/停止 */
  isMinimal?: boolean | undefined
  /** 提供时展示附件入口（文档上传/解析由业务层实现） */
  onAttachFile?: (() => void) | undefined
  /** 待发送附件列表；非空时在输入栏上方展示可移除的文件标签 */
  attachments?: readonly ChatComposerAttachment[] | undefined
  /** 移除指定下标的待发送附件 */
  onRemoveAttachment?: ((index: number) => void) | undefined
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
  hasAttach: boolean
  attachments: readonly ChatComposerAttachment[]
  composerMode: ChatComposerMode
  isVoiceRecording: boolean
  isVoiceCancelHint: boolean
  voiceElapsedSeconds: number
}

export interface ChatComposerActions {
  handleInput: (event: ChatInputEvent) => void
  handleAttachFile: () => void
  handleRemoveAttachment: (index: number) => void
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
