import { useState } from 'react'

import Taro from '@tarojs/taro'

import { AppError, toAppError } from '@/shared/lib/errors'
import { createClientMessageId } from '@/shared/lib/id'

import type { ChatRunEvent } from '../models/chat-events'
import {
  createIdleRunState,
  type ChatRunPhase,
  type ChatTranslationJobRef,
  type Conversation,
  type Message,
} from '../models/chat-types'
import type { StreamConnection } from '../services/chat-stream.service'
import { chatService, type ChatService } from '../services/chat.service'
import type { ChatStoreApi } from '../store/chat.store'
import { useChatStore } from '../store/chat.store'

const terminalPhases = new Set<ChatRunPhase>(['completed', 'failed', 'cancelled'])
const busyPhases = new Set<ChatRunPhase>(['submitting', 'queued', 'streaming', 'stopping'])
const MAX_MESSAGE_TEXT_LENGTH = 15000
// 覆盖后端 llm_request_timeout_seconds(60s) + 队列等待的最坏情况
const RECONCILE_MAX_ATTEMPTS = 80
const RECONCILE_INTERVAL_MS = 1500

class RunConnectionRegistry {
  private readonly connections = new Map<string, StreamConnection>()

  add(runId: string, connection: StreamConnection): void {
    this.connections.get(runId)?.abort()
    this.connections.set(runId, connection)
  }

  get(runId: string): StreamConnection | undefined {
    return this.connections.get(runId)
  }

  abort(runId: string): void {
    this.connections.get(runId)?.abort()
    this.connections.delete(runId)
  }

  remove(runId: string): void {
    this.connections.delete(runId)
  }
}

const defaultRunConnections = new RunConnectionRegistry()

export interface ChatControllerDependencies {
  api?: ChatService
  store?: ChatStoreApi
  createMessageId?: () => string
  now?: () => string
  connections?: RunConnectionRegistry
}

interface ChatSendResult {
  accepted: boolean
  /** 实际承载消息的会话 id；new 会话懒创建后返回真实 id，失败时也可能已创建 */
  conversationId: string | null
  /** 发送派发了文档翻译任务时的任务引用（无 generation run） */
  translationJobs?: ChatTranslationJobRef[] | undefined
}

interface ChatSendOptions {
  subSkillId?: string | null
  params?: Record<string, unknown> | undefined
  attachmentIds?: string[] | undefined
}

export interface ChatController {
  loadConversations: () => Promise<void>
  loadMoreConversations: () => Promise<boolean>
  createConversation: (title?: string) => Promise<Conversation | null>
  startNewConversation: () => void
  openConversation: (conversationId: string) => Promise<void>
  loadMessages: (conversationId: string) => Promise<void>
  sendText: (
    conversationId: string | null,
    text: string,
    skillId?: string | null,
    options?: ChatSendOptions,
  ) => Promise<ChatSendResult>
  stopGeneration: (conversationId: string) => Promise<void>
  retryGeneration: (conversationId: string) => Promise<void>
  renameConversation: (conversationId: string, title: string) => Promise<boolean>
  deleteConversation: (conversationId: string) => Promise<boolean>
  clearConversationError: () => void
}

export function createChatController({
  api = chatService,
  store = useChatStore,
  createMessageId = createClientMessageId,
  now = () => new Date().toISOString(),
  connections = defaultRunConnections,
}: ChatControllerDependencies = {}): ChatController {
  const reconcileRun = async (conversationId: string, runId: string) => {
    const phase = store.getState().runsByConversation[conversationId]?.phase ?? 'idle'
    if (terminalPhases.has(phase)) {
      return
    }
    for (let attempt = 0; attempt < RECONCILE_MAX_ATTEMPTS; attempt += 1) {
      try {
        const run = await api.getRun(runId)
        store.getState().applyDomainAction({ type: 'run_snapshot', conversationId, run })
        if (terminalPhases.has(run.status)) {
          return
        }
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'run_stream_error',
          conversationId,
          error: toAppError(error, 'REQUEST_FAILED'),
        })
        return
      }
      await new Promise((resolve) => {
        setTimeout(resolve, RECONCILE_INTERVAL_MS)
      })
    }
    // 超过最长生成窗口仍未终态：按可重试错误收口，避免 phase 永久卡 busy
    store.getState().applyDomainAction({
      type: 'run_stream_error',
      conversationId,
      error: new AppError({
        code: 'RUN_RECONCILE_TIMEOUT',
        message: '生成超时，请重试',
        retryable: true,
      }),
    })
  }

  const refreshConversationMessages = async (conversationId: string) => {
    try {
      const page = await api.listMessages({ conversationId })
      store.getState().applyDomainAction({ type: 'messages_loaded', conversationId, page })
    } catch {
      // 结构化消息的 done 后补拉失败不阻断；下次进入页面会重新加载
    }
  }

  const startRunStream = (conversationId: string, runId: string) => {
    try {
      const connection = api.streamRun({
        runId,
        onEvent: (event: ChatRunEvent) => {
          store.getState().applyDomainAction({ type: 'run_event', conversationId, event })
          if (event.type === 'done' || event.type === 'error') {
            connections.abort(runId)
            void refreshConversationMessages(conversationId)
          }
        },
        onError: (error: Error) => {
          connections.remove(runId)
          const phase = store.getState().runsByConversation[conversationId]?.phase
          if (phase && terminalPhases.has(phase)) {
            return
          }
          store.getState().applyDomainAction({
            type: 'run_stream_error',
            conversationId,
            error: toAppError(error, 'NETWORK_ERROR'),
          })
        },
        onComplete: () => {
          connections.remove(runId)
          void reconcileRun(conversationId, runId)
        },
      })
      connections.add(runId, connection)
    } catch (error) {
      store.getState().applyDomainAction({
        type: 'run_stream_error',
        conversationId,
        error: toAppError(error, 'NETWORK_ERROR'),
      })
    }
  }

  const controller: ChatController = {
    async loadConversations() {
      if (store.getState().conversationPhase === 'loading') {
        return
      }
      store.getState().applyDomainAction({ type: 'conversations_loading' })
      try {
        const page = await api.listConversations()
        store.getState().applyDomainAction({ type: 'conversations_loaded', page })
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'conversations_failed',
          error: toAppError(error, 'REQUEST_FAILED'),
        })
      }
    },

    async loadMoreConversations() {
      const cursor = store.getState().conversationCursor
      if (cursor === undefined || store.getState().conversationPhase === 'loading') {
        return false
      }
      try {
        const page = await api.listConversations({ cursor })
        store.getState().applyDomainAction({ type: 'conversations_loaded', page })
        return true
      } catch {
        return false
      }
    },

    async createConversation(title) {
      try {
        const conversation = await api.createConversation(title)
        store.getState().applyDomainAction({ type: 'conversation_upserted', conversation })
        store.getState().applyDomainAction({
          type: 'active_conversation_changed',
          conversationId: conversation.id,
        })
        return conversation
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'conversations_failed',
          error: toAppError(error, 'REQUEST_FAILED'),
        })
        return null
      }
    },

    startNewConversation() {
      store.getState().applyDomainAction({
        type: 'active_conversation_changed',
        conversationId: null,
      })
    },

    async openConversation(conversationId) {
      store.getState().applyDomainAction({
        type: 'active_conversation_changed',
        conversationId,
      })
      const phase = store.getState().messagePhaseByConversation[conversationId] ?? 'idle'
      if (phase === 'idle' || phase === 'error') {
        await controller.loadMessages(conversationId)
      }
    },

    async loadMessages(conversationId) {
      if (store.getState().messagePhaseByConversation[conversationId] === 'loading') {
        return
      }
      store.getState().applyDomainAction({ type: 'messages_loading', conversationId })
      try {
        const page = await api.listMessages({ conversationId })
        store.getState().applyDomainAction({ type: 'messages_loaded', conversationId, page })
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'messages_failed',
          conversationId,
          error: toAppError(error, 'REQUEST_FAILED'),
        })
      }
    },

    async sendText(conversationId, text, skillId, options) {
      const content = text.trim()
      if (content.length === 0) {
        return { accepted: false, conversationId: null }
      }

      let targetConversationId = conversationId
      if (targetConversationId !== null) {
        const currentRun = store.getState().runsByConversation[targetConversationId]
        if (currentRun && busyPhases.has(currentRun.phase)) {
          void Taro.showToast({ title: '正在生成中，请稍后', icon: 'none' })
          return { accepted: false, conversationId: targetConversationId }
        }
      }

      if (targetConversationId === null) {
        const conversation = await controller.createConversation(createConversationTitle(content))
        if (!conversation) {
          return { accepted: false, conversationId: null }
        }
        targetConversationId = conversation.id
      }

      if (content.length > MAX_MESSAGE_TEXT_LENGTH) {
        store.getState().applyDomainAction({
          type: 'send_failed',
          conversationId: targetConversationId,
          error: new AppError({
            code: 'MESSAGE_TEXT_TOO_LONG',
            message: '单条消息不能超过 15000 字',
          }),
        })
        return { accepted: false, conversationId: targetConversationId }
      }

      const clientMessageId = createMessageId()
      const createdAt = now()
      const optimisticMessage: Message = {
        id: clientMessageId,
        conversationId: targetConversationId,
        role: 'user',
        content: {
          type: 'text',
          text: content,
        },
        status: 'pending',
        createdAt,
      }

      store.getState().applyDomainAction({
        type: 'send_started',
        conversationId: targetConversationId,
        userMessage: optimisticMessage,
      })

      try {
        const accepted = await api.sendMessage({
          conversationId: targetConversationId,
          clientMessageId,
          text: content,
          skillId,
          subSkillId: options?.subSkillId ?? null,
          params: options?.params,
          attachmentIds: options?.attachmentIds,
        })
        store.getState().applyDomainAction({
          type: 'send_accepted',
          conversationId: targetConversationId,
          userMessage: accepted.userMessage,
          assistantMessageId: accepted.assistantMessageId,
          runId: accepted.runId,
        })
        if (accepted.runId !== null) {
          startRunStream(targetConversationId, accepted.runId)
        } else {
          // 翻译任务派发：无 run SSE，助手消息由后端回写 translation_jobs 卡片
          void refreshConversationMessages(targetConversationId)
        }
        return {
          accepted: true,
          conversationId: targetConversationId,
          translationJobs: accepted.translationJobs,
        }
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'send_failed',
          conversationId: targetConversationId,
          error: toAppError(error, 'REQUEST_FAILED'),
        })
        return { accepted: false, conversationId: targetConversationId }
      }
    },

    async stopGeneration(conversationId) {
      const run = store.getState().runsByConversation[conversationId] ?? createIdleRunState()
      if (run.runId === undefined) {
        return
      }

      store.getState().applyDomainAction({ type: 'run_stopping', conversationId })
      connections.abort(run.runId)

      try {
        const cancelledRun = await api.cancelRun(run.runId)
        store.getState().applyDomainAction({
          type: 'run_snapshot',
          conversationId,
          run: cancelledRun,
        })
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'run_stream_error',
          conversationId,
          error: toAppError(error, 'REQUEST_FAILED'),
        })
      }
    },

    async retryGeneration(conversationId) {
      const currentRun = store.getState().runsByConversation[conversationId]
      const runId = currentRun?.runId ?? ''
      if (runId.length === 0 || busyPhases.has(currentRun?.phase ?? 'idle')) {
        return
      }

      store.getState().applyDomainAction({ type: 'run_retrying', conversationId })
      try {
        const run = await api.retryRun(runId)
        store.getState().applyDomainAction({ type: 'run_snapshot', conversationId, run })
        startRunStream(conversationId, run.id)
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'run_stream_error',
          conversationId,
          error: toAppError(error, 'REQUEST_FAILED'),
        })
      }
    },

    async renameConversation(conversationId, title) {
      const normalized = title.trim()
      if (normalized.length === 0) {
        return false
      }
      try {
        const conversation = await api.renameConversation({
          conversationId,
          title: normalized,
        })
        store.getState().applyDomainAction({ type: 'conversation_upserted', conversation })
        return true
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'conversations_failed',
          error: toAppError(error, 'REQUEST_FAILED'),
        })
        return false
      }
    },

    async deleteConversation(conversationId) {
      try {
        await api.deleteConversation(conversationId)
        store.getState().applyDomainAction({ type: 'conversation_removed', conversationId })
        return true
      } catch (error) {
        store.getState().applyDomainAction({
          type: 'conversations_failed',
          error: toAppError(error, 'REQUEST_FAILED'),
        })
        return false
      }
    },

    clearConversationError() {
      store.getState().applyDomainAction({ type: 'conversation_error_cleared' })
    },
  }

  return controller
}

/**
 * 聊天编排 hook：返回绑定模块级 store/service 单例的 controller。
 * list 与 detail 两个页面共用同一份领域状态与 SSE 连接注册表。
 */
export function useChatController(): ChatController {
  const [controller] = useState(() => createChatController())
  return controller
}

function createConversationTitle(content: string): string {
  const normalized = content.replace(/\s+/g, ' ').trim()
  return normalized.length > 24 ? `${normalized.slice(0, 24)}…` : normalized
}
