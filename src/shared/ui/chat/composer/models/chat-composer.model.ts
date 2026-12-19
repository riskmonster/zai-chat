import type { ReactNode } from 'react'

import type {
  ChatActionSheetAction,
  ChatAttachment,
  ChatComposerMode,
  ChatInputEvent,
  ChatRunState,
  ChatToolAction,
  ChatTouchEvent,
  ChatVoiceMessage,
} from '../../models/chat-composer.model'

export interface ChatComposerProps {
  runState?: ChatRunState | undefined
  placeholder?: string | undefined
  initialDraft?: string | undefined
  /** 输入栏上方的上下文条（如已选技能），业务方注入 */
  contextBar?: ReactNode
  /** 「附件」按钮展开的动作面板项；与 toolsPanel 二选一，toolsPanel 优先 */
  toolActions?: readonly ChatToolAction[] | undefined
  /** 「附件」按钮展开的自定义面板内容（微信式底部面板），业务方注入 */
  toolsPanel?: ReactNode | undefined
  /** 输入框上方的附件/上下文 chips */
  attachments?: readonly ChatAttachment[] | undefined
  onVoiceSubmit?: ((voice: ChatVoiceMessage) => void) | undefined
  onRemoveAttachment?: ((attachmentId: string) => void) | undefined
  /** 输入栏下方的错误/提示文案 */
  composerNotice?: string | undefined
  /** 输入栏底部的免责说明，缺省不渲染 */
  disclaimer?: string | undefined
  onSubmit: (text: string) => boolean | undefined | Promise<boolean | undefined>
  onStop?: (() => void) | undefined
  onToolAction?: ((actionId: string) => void) | undefined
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
  contextBar: ReactNode
  composerNotice: string | undefined
  disclaimer: string | undefined
  toolActions: readonly ChatToolAction[]
  toolSheetActions: readonly { name: string; subname?: string; value: string }[]
  toolsPanel: ReactNode | undefined
  isToolPanelOpen: boolean
  hasToolPanel: boolean
  isToolSheetOpen: boolean
  attachments: readonly ChatAttachment[]
  composerMode: ChatComposerMode
  isVoiceRecording: boolean
  isVoiceCancelHint: boolean
  voiceElapsedSeconds: number
}

export interface ChatComposerActions {
  handleInput: (event: ChatInputEvent) => void
  handlePrimaryAction: () => void
  handleToggleTools: () => void
  handleToolSheetClose: () => void
  handleToolActionSelect: (action: ChatActionSheetAction) => void
  handleToggleVoiceMode: () => void
  handleVoiceTouchStart: (event: ChatTouchEvent) => void
  handleVoiceTouchMove: (event: ChatTouchEvent) => void
  handleVoiceTouchEnd: () => void
  handleVoiceTouchCancel: () => void
  handleRemoveAttachment: (attachmentId: string) => void
}

export interface ChatComposerController {
  model: ChatComposerModel
  actions: ChatComposerActions
}
