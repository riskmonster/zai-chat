import { formatChatDayLabel } from '@/shared/lib/datetime'
import type { ChatRunState, ChatVoiceMessage } from '@/shared/ui/chat/models/chat-composer.model'
import type { ChatMessage, ChatMessageAction } from '@/shared/ui/chat/models/chat-message.model'
import type { ChatFormSchema } from '@/shared/ui/chat/form/models/chat-form.model'
import type { ChatGuideSchema } from '@/shared/ui/chat/guide/models/chat-guide.model'
import type { ChatDetailModel, ChatMessageView } from './chat-view-model'

export enum ChatMessageActionId {
  COPY = 'copy',
  SPEAK = 'speak',
  SHARE = 'share',
  RETRY = 'retry',
}

interface ChatDetailPageModel extends ChatDetailModel {
  chatMessages: readonly ChatMessage[]
  chatRunState: ChatRunState
  /** 入口会话标识：history/skill/new，由路由参数解析 */
  sessionKey: string
  /** 技能入口预设的输入框占位文案 */
  composerPlaceholder: string | undefined
  /** 技能模块新建入口：空态渲染入口面板（引导 + 入口表单），输入栏禁用语音切换 */
  isSkillEntry: boolean
  /** 首进引导：问候语 + 分步提示 + CTA（后端 ui.guide 下发，二级覆盖一级） */
  entryGuide: ChatGuideSchema | undefined
  /** 入口表单（GET /skills/{id}/entry-form 归一化）；undefined 表示加载中或该技能无入口表单 */
  entryForm: ChatFormSchema | undefined
  /** 入口表单拉取进行中：面板内表单区暂不渲染，避免闪烁 */
  isEntryFormLoading: boolean
  /** 「开始问答」CTA 触发的面板滚动目标；undefined 表示尚未触发 */
  entryScrollIntoView: string | undefined
  /** 引导步骤/目录条目点击后的输入框草稿注入 */
  draftSeed: { text: string; seq: number } | undefined
  /** 「开始问答」CTA 触发的输入框聚焦请求；undefined 表示尚未触发 */
  composerFocusSeed: { seq: number } | undefined
  composerNotice: string | undefined
}

interface ChatDetailPageActions {
  reloadMessages: () => void
  retryGeneration: () => void
  sendText: (text: string) => Promise<boolean>
  submitChatText: (text: string) => Promise<boolean>
  /** cascade 表单字段懒解析选项（透传给 Chat → 表单渲染上下文） */
  resolveFormOptions: (
    source: string,
    selections: Record<string, string>,
  ) => Promise<readonly string[]>
  /** 「开始问答」CTA：有入口表单时滚动定位到表单，无表单时聚焦输入框 */
  handleGuideStart: () => void
  handleVoiceSubmit: (voice: ChatVoiceMessage) => void
  /** 入口表单提交：值收敛为 params 暂存，不发送消息 */
  handleEntryFormSubmit: (values: Record<string, string>) => void
  handleFormSubmit: (messageId: string, values: Record<string, string>) => void
  resolveMessageActions: (message: ChatMessage) => readonly ChatMessageAction[]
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
  entryFormSubmitted: '已记录参数，发送消息后生效',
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
      ...(message.suggestions !== undefined ? { suggestions: message.suggestions } : {}),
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
