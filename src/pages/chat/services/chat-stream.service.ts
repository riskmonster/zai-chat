import * as v from 'valibot'

import { streamSse, type StreamConnection } from '@/shared/api/sse'
import { getConfiguredAccessToken } from '@/shared/api/openapi-request'
import { API_BASE_URL } from '@/shared/config/environment'

import type { ChatRunEvent } from '../models/chat-events'

export type { StreamConnection } from '@/shared/api/sse'

const TERMINAL_EVENT_TYPES = new Set(['done', 'error'])
const DEFAULT_MAX_RECONNECTS = 3
const DEFAULT_RECONNECT_DELAY_MS = 800

export interface StreamRunEventsOptions {
  runId: string
  after?: number
  maxReconnects?: number
  reconnectDelayMs?: number
  getAccessToken?: () => string | null
  onEvent: (event: ChatRunEvent) => void
  onError?: (error: Error) => void
  onComplete?: () => void
}

export function streamRunEvents(options: StreamRunEventsOptions): StreamConnection {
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
    return `${API_BASE_URL}/api/v1/runs/${encodeURIComponent(options.runId)}/events${after}`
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
            const event = parseChatRunEvent(message.data)
            if (event.sequence <= lastSequence) {
              return
            }
            lastSequence = event.sequence
            reconnectAttempts = 0
            if (TERMINAL_EVENT_TYPES.has(event.type)) {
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

const eventBaseFields = {
  sequence: v.pipe(v.number(), v.integer(), v.minValue(0)),
  runId: nonEmptyString,
  messageId: v.optional(nonEmptyString),
} as const

const chatRunEventSchema = v.variant('type', [
  v.object({
    ...eventBaseFields,
    type: v.literal('meta'),
    data: v.object({
      messageId: nonEmptyString,
      modelAlias: nonEmptyString,
      requestId: nonEmptyString,
    }),
  }),
  v.object({
    ...eventBaseFields,
    type: v.literal('delta'),
    data: v.object({ text: v.string() }),
  }),
  v.object({
    ...eventBaseFields,
    type: v.literal('usage'),
    data: v.object({
      inputTokens: v.number(),
      outputTokens: v.number(),
    }),
  }),
  v.object({
    ...eventBaseFields,
    type: v.literal('tool'),
    data: v.object({
      tool: nonEmptyString,
      status: v.picklist(['started', 'succeeded', 'failed']),
      code: v.optional(v.string()),
    }),
  }),
  v.object({
    ...eventBaseFields,
    type: v.literal('done'),
    data: v.object({
      status: v.picklist(['completed', 'cancelled', 'failed']),
      completedAt: nonEmptyString,
      suggestions: v.optional(v.array(nonEmptyString)),
    }),
  }),
  v.object({
    ...eventBaseFields,
    type: v.literal('error'),
    data: v.object({
      code: nonEmptyString,
      message: nonEmptyString,
      retryable: v.boolean(),
    }),
  }),
  v.object({
    ...eventBaseFields,
    type: v.literal('heartbeat'),
    data: v.object({ serverTime: nonEmptyString }),
  }),
])

export function parseChatRunEvent(payload: string): ChatRunEvent {
  let raw: unknown
  try {
    raw = JSON.parse(payload)
  } catch {
    throw new Error('Invalid SSE event')
  }
  const result = v.safeParse(chatRunEventSchema, raw)
  if (!result.success) {
    throw new Error('Invalid SSE event')
  }
  return result.output
}
