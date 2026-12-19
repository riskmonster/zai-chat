export type ChatRunState = 'idle' | 'submitting' | 'running' | 'stopping'

export type ChatComposerMode = 'text' | 'voice'

export interface ChatVoiceMessage {
  /** 录音文件的临时路径（小程序本地路径） */
  tempFilePath: string
  /** 录音总时长，单位毫秒 */
  durationMs: number
}

export interface ChatAttachment {
  id: string
  label: string
  kind?: string | undefined
  /** 图片类附件的预览地址（小程序临时路径或网络地址） */
  thumbUrl?: string | undefined
}

export interface ChatToolAction {
  id: string
  label: string
  subname?: string | undefined
}

export interface ChatInputEvent {
  detail: {
    value: string
  }
}

interface ChatTouchPoint {
  clientY: number
}

export interface ChatTouchEvent {
  touches?: readonly ChatTouchPoint[] | undefined
}

export interface ChatScrollEvent {
  detail: {
    scrollTop: number
  }
}

export interface ChatActionSheetAction {
  value?: unknown
}

/** 表单提交回调：messageId 定位来源消息，values 为字段键值对 */
export type ChatFormSubmitHandler = (
  messageId: string,
  values: Record<string, string>,
) => void | Promise<void>

export const CHAT_COMPOSER_COPY = {
  sendAria: '发送消息',
  stopAria: '停止生成',
  toolAria: '更多功能',
  toolSheetTitle: '选择操作',
  cancel: '取消',
  toolUnavailable: '该能力将在后续版本开放',
  generating: '当前正在生成，请先停止',
  sendLabel: '发送',
  stopLabel: '停止',
  inputPlaceholder: '输入消息',
  holdToTalk: '按住 说话',
  voiceRelease: '松开 发送',
  voiceCancel: '松开取消',
  voiceTooShort: '说话时间太短',
  voiceRecordFailed: '录音失败，请重试',
  voiceUnavailable: '当前环境不支持语音输入',
  voiceToggleAria: '切换语音输入',
  keyboardToggleAria: '切换键盘输入',
  removeAttachmentAria: '移除附件',
  maxLength: 2000,
  charCountThreshold: 1800,
} as const

export const CHAT_VOICE = {
  cancelDistancePx: 80,
  minDurationMs: 600,
  tickMs: 250,
  /** 单次录音上限，超时由录音机自动停止 */
  maxDurationMs: 60_000,
} as const
