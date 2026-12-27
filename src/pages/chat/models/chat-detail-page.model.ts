import { formatChatDayLabel } from '@/shared/lib/datetime'
import type { ChatRunState, ChatVoiceMessage } from '@/shared/ui/chat/models/chat-composer.model'
import type { ChatMessage, ChatMessageAction } from '@/shared/ui/chat/models/chat-message.model'
import type {
  ChatCatalogDiscipline,
  ChatGreeting,
} from '@/shared/ui/chat/entry-guide/models/chat-entry-guide.model'
import type { ChatDetailModel, ChatMessageView } from './chat-view-model'
import type { ChatTranslationJobPanelModel } from './chat-translation-job.model'

export enum ChatMessageActionId {
  COPY = 'copy',
  SPEAK = 'speak',
  SHARE = 'share',
  RETRY = 'retry',
}

/** 消息气泡下方的业务附加内容：助手翻译任务卡片（历史消息回读） */
export interface ChatMessageExtra {
  kind: 'translationJobs'
  jobs: readonly { jobId: string; panel: ChatTranslationJobPanelModel }[]
}

interface ChatDetailPageModel extends ChatDetailModel {
  chatMessages: readonly ChatMessage[]
  chatRunState: ChatRunState
  /** 入口会话标识：history/skill/new，由路由参数解析 */
  sessionKey: string
  /** 技能入口预设的输入框占位文案 */
  composerPlaceholder: string | undefined
  /** 技能模块新建入口：空态渲染引导，输入栏禁用语音切换 */
  isSkillEntry: boolean
  /** 技能入口打招呼块（后端 ui.greeting 下发）；无 greeting 时为空态不渲染引导 */
  entryGreeting: ChatGreeting | undefined
  /** 语料库目录（GET /corpus/catalog）；undefined 表示加载中 */
  corpusCatalog: readonly ChatCatalogDiscipline[] | undefined
  /** 引导步骤点击后的输入框草稿注入 */
  draftSeed: { text: string; seq: number } | undefined
  /** 文档翻译直传进行中（禁用入口按钮） */
  isDocumentTranslating: boolean
  /** 消息区底部的独立翻译任务卡片（直传创建，不绑定消息） */
  translationJobPanels: readonly { jobId: string; panel: ChatTranslationJobPanelModel }[]
  /** messageId → 气泡下方附加内容（翻译任务卡片） */
  messageExtras: Readonly<Record<string, ChatMessageExtra>>
  composerNotice: string | undefined
}

interface ChatDetailPageActions {
  reloadMessages: () => void
  retryGeneration: () => void
  sendText: (text: string) => Promise<boolean>
  submitChatText: (text: string) => Promise<boolean>
  handleVoiceSubmit: (voice: ChatVoiceMessage) => void
  pressGuideStep: (prompt: string) => void
  handleTranslateDocument: () => void
  handleFormSubmit: (messageId: string, values: Record<string, string>) => void
  resolveMessageActions: (message: ChatMessage) => readonly ChatMessageAction[]
  handleMessageAction: (messageId: string, actionId: string) => void
  stopGeneration: () => void
  dismissTranslationJob: (jobId: string) => void
  toggleTranslationJobPage: (jobId: string, pageNo: number) => void
  cancelTranslationJob: (jobId: string) => void
  downloadTranslationJob: (jobId: string) => void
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
  copied: '已复制',
  copyFailed: '复制失败',
  speakUnavailable: '朗读能力将在语音 API 接入后开放',
  shareHint: '请使用右上角菜单分享',
  voiceTranscribing: '语音识别中',
  voiceEmpty: '未识别到语音内容，请重试',
  generating: '当前正在生成，请先停止',
  retrievingActivity: '正在检索资料',
  stoppingActivity: '正在停止',
  sendErrorFallback: '发送失败',
  sendErrorHint: '请检查网络后重试',
  translateFromWeChat: '从微信聊天选择 PDF 文档',
  translateFromAlbum: '从相册或拍摄选择图片',
  exportOpened: '译文文件已生成',
  translationJobCreating: '创建翻译任务中',
  translationJobCreated: '已创建翻译任务',
  translateDocument: '文档翻译',
  translationJobCreateFailed: '翻译任务创建失败，请重试',
  translationJobDownloadFailed: '译文下载失败，请重试',
  translationJobCancelFailed: '取消任务失败，请重试',
} as const

const MESSAGE_ACTION_LABELS: Record<ChatMessageActionId, string> = {
  [ChatMessageActionId.COPY]: '复制',
  [ChatMessageActionId.SPEAK]: '朗读',
  [ChatMessageActionId.SHARE]: '分享',
  [ChatMessageActionId.RETRY]: '重新生成',
}

/** 提交/排队空窗期的合成思考消息 id；真实 pending 消息出现后由 isThinking 去重替代 */
export const PENDING_THINKING_MESSAGE_ID = '__pending-thinking__'

/**
 * 发送请求在途（submitting）或新会话尚未回执时，消息列表中没有 pending
 * 助手消息；此时补一条合成思考消息，让用户立即看到「正在思考」反馈。
 * 已存在思考消息或正在流式输出文本时不追加。
 */
export function appendPendingThinkingMessage(
  messages: readonly ChatMessage[],
  shouldShow: boolean,
  activityLabel: string | undefined,
): ChatMessage[] {
  if (!shouldShow) {
    return [...messages]
  }
  if (messages.some((message) => message.isThinking === true)) {
    return [...messages]
  }
  const last = messages[messages.length - 1]
  if (last?.role === 'assistant' && last.isStreaming === true && last.text.length > 0) {
    return [...messages]
  }
  return [
    ...messages,
    {
      id: PENDING_THINKING_MESSAGE_ID,
      role: 'assistant',
      text: '',
      isThinking: true,
      activityLabel,
    },
  ]
}

export function toChatMessages(
  messages: readonly ChatMessageView[],
  activityLabel?: string,
): ChatMessage[] {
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
      ...(message.role === 'assistant' ? { render: message.render } : {}),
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

/** 思考态阶段文案：停止中 > 工具调用中 > undefined（消息列表默认「正在思考」） */
export function resolveChatActivityLabel(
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

export function toChatRunState(runPhase: ChatDetailModel['runPhase']): ChatRunState {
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
  message: ChatMessage,
  context: { latestAssistantId: string | null; canRetry: boolean },
): readonly ChatMessageAction[] {
  const actions: ChatMessageAction[] = []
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
