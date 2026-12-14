import { formatChatDayLabel } from '@/shared/lib/datetime'
import type {
  ChatPanelAttachment,
  ChatPanelMessage,
  ChatPanelMessageAction,
  ChatPanelRunState,
} from '@/shared/ui/chat-panel/models/chat-panel.model'
import type { ChatDetailModel, ChatMessageView } from './chat-view-model'

export enum ChatMessageActionId {
  COPY = 'copy',
  SPEAK = 'speak',
  SHARE = 'share',
  RETRY = 'retry',
}

interface ChatDetailPageModel extends ChatDetailModel {
  panelMessages: readonly ChatPanelMessage[]
  panelRunState: ChatPanelRunState
  /** 入口会话标识：history/skill/new，由路由参数解析 */
  sessionKey: string
  initialPrompt: string
  /** 技能入口预设的输入框占位文案 */
  composerPlaceholder: string | undefined
  panelAttachments: readonly ChatPanelAttachment[]
  composerNotice: string | undefined
}

interface ChatDetailPageActions {
  reloadMessages: () => void
  retryGeneration: () => void
  sendText: (text: string) => Promise<boolean>
  sendSuggestedText: (text: string) => void
  submitPanelText: (text: string) => Promise<boolean>
  pickChatRecord: () => void
  pickAlbumFile: () => void
  removePanelAttachment: (attachmentId: string) => void
  handleVoiceSubmit: (durationMs: number) => void
  resolveMessageActions: (message: ChatPanelMessage) => readonly ChatPanelMessageAction[]
  handleMessageAction: (messageId: string, actionId: string) => void
  stopGeneration: () => void
}

export interface ChatDetailPageController {
  model: ChatDetailPageModel
  actions: ChatDetailPageActions
}

export const CHAT_DETAIL_PAGE_COPY = {
  navigationTitle: '小翟 AI',
  reload: '重新加载',
  retry: '重新生成',
  retryFallback: '生成未完成，请重试',
  disclaimer: '内容由 AI 生成，请核对重要信息',
  welcomeTitle: '有什么想聊的？',
  welcomeDescription: '直接提问，或点 + 发送图片与聊天记录。',
  copied: '已复制',
  copyFailed: '复制失败',
  speakUnavailable: '朗读能力将在语音 API 接入后开放',
  shareHint: '请使用右上角菜单分享',
  chatRecordAction: '聊天记录',
  albumAction: '相册',
  voiceTranscribing: '语音识别中',
  mediaUploading: '文件上传中',
  mediaUploadFailed: '文件上传失败，请重试',
  chatRecordReadFailed: '读取聊天记录失败，请重试',
  chatRecordEmpty: '所选文件内容为空',
  albumPickFailed: '打开相册失败，请重试',
  generating: '当前正在生成，请先停止',
  retrievingActivity: '正在检索资料',
  stoppingActivity: '正在停止',
  sendErrorFallback: '发送失败',
  sendErrorHint: '请检查网络后重试',
} as const

export const CHAT_RECORD_MAX_CHARS = 8000
export const MEDIA_UPLOAD_DELAY_MS = 800
export const VOICE_TRANSCRIBE_DELAY_MS = 1200

export interface ChatRecordAttachment {
  id: string
  name: string
  text: string
}

export interface PanelMediaAttachment {
  id: string
  label: string
  kind: 'image' | 'video'
  tempFilePath: string
}

const MEDIA_MARKERS: Record<PanelMediaAttachment['kind'], string> = {
  image: '[图片]',
  video: '[视频]',
}

export function composeOutgoingText(
  text: string,
  chatRecord: ChatRecordAttachment | null,
  mediaAttachments: readonly PanelMediaAttachment[] = [],
): string {
  const trimmedText = text.trim()
  const mediaPrefix = mediaAttachments.map((item) => MEDIA_MARKERS[item.kind]).join(' ')
  const parts: string[] = []
  if (chatRecord !== null) {
    const recordText = chatRecord.text.slice(0, CHAT_RECORD_MAX_CHARS)
    parts.push(`【聊天记录：${chatRecord.name}】\n${recordText}`)
  }
  if (mediaPrefix.length > 0) {
    parts.push(mediaPrefix)
  }
  if (trimmedText.length > 0) {
    parts.push(trimmedText)
  }
  return parts.join('\n\n')
}

export const MOCK_VOICE_TRANSCRIPTS = [
  '今天天气怎么样',
  '帮我推荐一部周末看的电影',
  '把这句话翻译成英文：今天天气不错',
  '提醒我明天早上八点开会',
  '讲个简短的冷笑话',
] as const

export function pickMockVoiceTranscript(seed: number): string {
  const index = Math.abs(Math.trunc(seed)) % MOCK_VOICE_TRANSCRIPTS.length
  return MOCK_VOICE_TRANSCRIPTS[index] ?? MOCK_VOICE_TRANSCRIPTS[0]
}

const MESSAGE_ACTION_LABELS: Record<ChatMessageActionId, string> = {
  [ChatMessageActionId.COPY]: '复制',
  [ChatMessageActionId.SPEAK]: '朗读',
  [ChatMessageActionId.SHARE]: '分享',
  [ChatMessageActionId.RETRY]: '重新生成',
}

export function toChatPanelMessages(
  messages: readonly ChatMessageView[],
  activityLabel?: string,
): ChatPanelMessage[] {
  let previousDayKey = ''
  return messages.map((message) => {
    const date = new Date(message.createdAt)
    const dayKey = Number.isNaN(date.getTime()) ? '' : date.toDateString()
    const dayLabel =
      dayKey.length > 0 && dayKey !== previousDayKey ? formatChatDayLabel(date) : undefined
    previousDayKey = dayKey
    return {
      id: message.id,
      role: message.role,
      text: message.text,
      render: message.render,
      timeLabel: message.timeLabel,
      dayLabel,
      isThinking: message.isThinking,
      isStreaming: message.isStreaming,
      stateLabel: message.stateLabel,
      isErrorState: message.isErrorState,
      activityLabel: message.isThinking ? activityLabel : undefined,
    }
  })
}

/** 思考态阶段文案：停止中 > 工具调用中 > undefined（面板默认「正在思考」） */
export function resolvePanelActivityLabel(
  runPhase: ChatDetailModel['runPhase'],
  isRunToolActive: boolean,
): string | undefined {
  if (runPhase === 'stopping') {
    return CHAT_DETAIL_PAGE_COPY.stoppingActivity
  }
  if (isRunToolActive) {
    return CHAT_DETAIL_PAGE_COPY.retrievingActivity
  }
  return undefined
}

export function isChatRunBusy(runPhase: ChatDetailModel['runPhase']): boolean {
  return (
    runPhase === 'submitting' ||
    runPhase === 'queued' ||
    runPhase === 'streaming' ||
    runPhase === 'stopping'
  )
}

export function toChatPanelRunState(runPhase: ChatDetailModel['runPhase']): ChatPanelRunState {
  if (runPhase === 'stopping') {
    return 'stopping'
  }
  if (runPhase === 'queued' || runPhase === 'streaming') {
    return 'running'
  }
  if (runPhase === 'submitting') {
    return 'submitting'
  }
  return 'idle'
}

export function resolveChatMessageActions(
  message: ChatPanelMessage,
  context: { latestAssistantId: string | null; canRetry: boolean },
): readonly ChatPanelMessageAction[] {
  const actions: ChatPanelMessageAction[] = []
  const canActOnText = message.text.length > 0 && message.isThinking !== true
  if (message.role === 'assistant' && canActOnText) {
    actions.push(
      { id: ChatMessageActionId.COPY, label: MESSAGE_ACTION_LABELS[ChatMessageActionId.COPY] },
      { id: ChatMessageActionId.SPEAK, label: MESSAGE_ACTION_LABELS[ChatMessageActionId.SPEAK] },
      { id: ChatMessageActionId.SHARE, label: MESSAGE_ACTION_LABELS[ChatMessageActionId.SHARE] },
    )
    if (message.id === context.latestAssistantId && context.canRetry) {
      actions.push({
        id: ChatMessageActionId.RETRY,
        label: MESSAGE_ACTION_LABELS[ChatMessageActionId.RETRY],
      })
    }
    return actions
  }
  if (message.role === 'user' && canActOnText) {
    actions.push({
      id: ChatMessageActionId.COPY,
      label: MESSAGE_ACTION_LABELS[ChatMessageActionId.COPY],
    })
  }
  return actions
}
