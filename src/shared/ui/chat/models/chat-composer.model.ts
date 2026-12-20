export type ChatRunState = 'idle' | 'submitting' | 'running' | 'stopping'

export type ChatComposerMode = 'text' | 'voice'

export interface ChatVoiceMessage {
  /** 录音文件的临时路径（小程序本地路径） */
  tempFilePath: string
  /** 录音总时长，单位毫秒 */
  durationMs: number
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

/** 输入栏待发送附件的展示模型；上传与移除由业务层实现 */
export interface ChatComposerAttachment {
  fileName: string
}

export const CHAT_COMPOSER_COPY = {
  sendAria: '发送消息',
  stopAria: '停止生成',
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
  attachAria: '添加文档',
  maxLength: 15000,
  charCountThreshold: 14000,
} as const

export const CHAT_VOICE = {
  cancelDistancePx: 80,
  minDurationMs: 600,
  tickMs: 250,
  /** 单次录音上限，超时由录音机自动停止 */
  maxDurationMs: 60_000,
} as const
