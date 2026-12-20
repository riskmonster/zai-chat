import * as v from 'valibot'

import { streamSse, type StreamConnection } from '@/shared/api/sse'
import { getConfiguredAccessToken } from '@/shared/api/openapi-request'
import { API_BASE_URL } from '@/shared/config/environment'

import {
  TERMINAL_TRANSLATION_JOB_STATUSES,
  type ChatTranslationJobEvent,
} from '../models/chat-translation-job.model'

export type { StreamConnection } from '@/shared/api/sse'

const DEFAULT_MAX_RECONNECTS = 5
const DEFAULT_RECONNECT_DELAY_MS = 800

export interface StreamJobEventsOptions {
  jobId: string
  after?: number
  maxReconnects?: number
  reconnectDelayMs?: number
  getAccessToken?: () => string | null
  onEvent: (event: ChatTranslationJobEvent) => void
  onError?: (error: Error) => void
  onComplete?: () => void
}

/**
 * 翻译任务事件流：复用 run SSE 的断线重连与游标续传；job 终态由服务端
 * 关闭流（job_events 只读回放），客户端以 job 事件 status 判定终态。
 */
export function streamJobEvents(options: StreamJobEventsOptions): StreamConnection {
  const maxReconnects = options.maxReconnects ?? DEFAULT_MAX_RECONNECTS
  const reconnectDelayMs = options.reconnectDelayMs ?? DEFAULT_RECONNECT_DELAY_MS
  const resumeAfter = options.after ?? -1
  let lastSequence = -1
  let didSeeTerminalEvent = false
  let reconnectAttempts = 0
  let isAborted = false
  let reconnectTimer: ReturnType<typeof setTimeout> | undefined
  let activeConnection: StreamConnection | undefined
  let lastError: Error | undefined

  const buildUrl = () => {
    const cursor = Math.max(lastSequence, resumeAfter)
    const after = cursor >= 0 ? `?after=${encodeURIComponent(String(cursor))}` : ''
    return `${API_BASE_URL}/api/v1/translations/${encodeURIComponent(options.jobId)}/events${after}`
  }

  const fail = (error: Error) => {
    isAborted = true
    options.onError?.(error)
  }

  const scheduleReconnect = () => {
    if (isAborted || didSeeTerminalEvent) {
      if (!isAborted) {
        options.onComplete?.()
      }
      return
    }
    if (reconnectAttempts >= maxReconnects) {
      fail(lastError ?? new Error('SSE connection lost'))
      return
    }
    reconnectAttempts += 1
    reconnectTimer = setTimeout(() => {
      reconnectTimer = undefined
      connect()
    }, reconnectDelayMs * reconnectAttempts)
  }

  const connect = () => {
    if (isAborted) {
      return
    }
    try {
      activeConnection = streamSse({
        url: buildUrl(),
        getAccessToken: options.getAccessToken ?? getConfiguredAccessToken,
        onMessage: (message) => {
          if (message.event === 'heartbeat') {
            return
          }
          try {
            const event = parseJobEvent(message.data)
            if (event.sequence <= lastSequence) {
              return
            }
            lastSequence = event.sequence
            reconnectAttempts = 0
            if (event.type === 'job' && TERMINAL_TRANSLATION_JOB_STATUSES.has(event.data.status)) {
              didSeeTerminalEvent = true
            }
            options.onEvent(event)
          } catch (error) {
            options.onError?.(error instanceof Error ? error : new Error(String(error)))
          }
        },
        onError: (error) => {
          activeConnection = undefined
          lastError = error
          scheduleReconnect()
        },
        onComplete: () => {
          activeConnection = undefined
          scheduleReconnect()
        },
      })
    } catch (error) {
      lastError = error instanceof Error ? error : new Error(String(error))
      scheduleReconnect()
    }
  }

  connect()

  return {
    abort: () => {
      isAborted = true
      if (reconnectTimer !== undefined) {
        clearTimeout(reconnectTimer)
        reconnectTimer = undefined
      }
      activeConnection?.abort()
      activeConnection = undefined
    },
  }
}

const nonEmptyString = v.pipe(v.string(), v.minLength(1))

const optionalString = v.optional(v.nullable(v.string()))

const jobEventDataSchema = v.object({
  status: nonEmptyString,
  errorCode: optionalString,
  artifactFileId: optionalString,
})

const translationBlockSchema = v.object({
  type: v.string(),
  text: v.string(),
})

const pageEventDataSchema = v.object({
  pageNo: v.pipe(v.number(), v.integer(), v.minValue(1)),
  status: nonEmptyString,
  errorCode: optionalString,
  translatedBlocks: v.optional(v.nullable(v.array(translationBlockSchema))),
  charCount: v.optional(v.nullable(v.pipe(v.number(), v.integer(), v.minValue(0)))),
})

const jobEventSchema = v.variant('type', [
  v.object({
    sequence: v.pipe(v.number(), v.integer(), v.minValue(0)),
    type: v.literal('job'),
    jobId: nonEmptyString,
    data: jobEventDataSchema,
  }),
  v.object({
    sequence: v.pipe(v.number(), v.integer(), v.minValue(0)),
    type: v.literal('page'),
    jobId: nonEmptyString,
    data: pageEventDataSchema,
  }),
])

export function parseJobEvent(payload: string): ChatTranslationJobEvent {
  let raw: unknown
  try {
    raw = JSON.parse(payload)
  } catch {
    throw new Error('Invalid SSE event')
  }
  const result = v.safeParse(jobEventSchema, raw)
  if (!result.success) {
    throw new Error('Invalid SSE event')
  }
  const event = result.output
  if (event.type === 'job') {
    return {
      sequence: event.sequence,
      type: 'job',
      jobId: event.jobId,
      data: {
        status: event.data.status,
        errorCode: event.data.errorCode ?? null,
        artifactFileId: event.data.artifactFileId ?? null,
      },
    }
  }
  return {
    sequence: event.sequence,
    type: 'page',
    jobId: event.jobId,
    data: {
      pageNo: event.data.pageNo,
      status: event.data.status,
      errorCode: event.data.errorCode ?? null,
      translatedBlocks: event.data.translatedBlocks ?? null,
      charCount: event.data.charCount ?? null,
    },
  }
}
