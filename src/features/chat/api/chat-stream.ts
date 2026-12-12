import { streamSse, type StreamConnection } from '@/shared/api/sse'
import { getConfiguredAccessToken } from '@/shared/api/openapi-request'
import { API_BASE_URL } from '@/shared/config/environment'

import type { ChatRunEvent } from '../model/chat-events'

export type { StreamConnection } from '@/shared/api/sse'

const EVENT_TYPES = new Set(['meta', 'delta', 'usage', 'tool', 'done', 'error', 'heartbeat'])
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

export function parseChatRunEvent(payload: string): ChatRunEvent {
  const event = JSON.parse(payload) as ChatRunEvent
  if (
    !Number.isInteger(event.sequence) ||
    event.sequence < 0 ||
    !event.runId ||
    !EVENT_TYPES.has(event.type) ||
    !isValidEventData(event)
  ) {
    throw new Error('Invalid SSE event')
  }
  return event
}

function isValidEventData(event: ChatRunEvent): boolean {
  switch (event.type) {
    case 'meta':
      return (
        isNonEmptyString(event.data.messageId) &&
        isNonEmptyString(event.data.modelAlias) &&
        isNonEmptyString(event.data.requestId)
      )
    case 'delta':
      return typeof event.data.text === 'string'
    case 'usage':
      return Number.isFinite(event.data.inputTokens) && Number.isFinite(event.data.outputTokens)
    case 'tool':
      return (
        isNonEmptyString(event.data.tool) &&
        ['started', 'succeeded', 'failed'].includes(event.data.status)
      )
    case 'done':
      return (
        ['completed', 'cancelled', 'failed'].includes(event.data.status) &&
        isNonEmptyString(event.data.completedAt)
      )
    case 'error':
      return (
        isNonEmptyString(event.data.code) &&
        isNonEmptyString(event.data.message) &&
        typeof event.data.retryable === 'boolean'
      )
    case 'heartbeat':
      return isNonEmptyString(event.data.serverTime)
  }
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === 'string' && value.length > 0
}
