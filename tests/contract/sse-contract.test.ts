/**
 * Contract tests: SSE event stream conforms to docs/api/sse-events.md.
 *
 * Replays the documented wire sequences through `streamRunEvents` and asserts
 * the client-side guarantees: ordered delivery, sequence dedup, heartbeat
 * passthrough semantics, exactly-one terminal event, `?after=` resume cursor,
 * and schema rejection of malformed payloads.
 */

import { beforeEach, describe, expect, it, vi } from 'vitest'

import { streamRunEvents } from '@/pages/chat/services/chat-stream.service'
import type { ChatRunEvent } from '@/pages/chat/models/chat-events'

interface SseTransportOptions {
  url: string
  onMessage: (message: { event?: string; id?: string; data: string }) => void
  onError: (error: Error) => void
  onComplete: () => void
}

const { streamSseMock } = vi.hoisted(() => ({
  streamSseMock: vi.fn<(options: SseTransportOptions) => { abort: () => void }>(),
}))

vi.mock('@/shared/api/sse', () => ({
  streamSse: streamSseMock,
}))
vi.mock('@/shared/api/openapi-request', () => ({
  getConfiguredAccessToken: () => 'fixture-token',
}))

const RUN_ID = 'run-contract-1'
const MESSAGE_ID = 'msg-contract-1'

function eventPayload(sequence: number, type: string, data: Record<string, unknown>): string {
  return JSON.stringify({ sequence, type, runId: RUN_ID, messageId: MESSAGE_ID, data })
}

function connect(options: {
  onEvent?: ((event: ChatRunEvent) => void) | undefined
  onError?: ((error: Error) => void) | undefined
  onComplete?: (() => void) | undefined
  after?: number | undefined
  maxReconnects?: number | undefined
  reconnectDelayMs?: number | undefined
}): SseTransportOptions[] {
  const connections: SseTransportOptions[] = []
  streamSseMock.mockImplementation((transport) => {
    connections.push(transport)
    return { abort: vi.fn() }
  })
  streamRunEvents({
    runId: RUN_ID,
    getAccessToken: () => 'fixture-token',
    onEvent: options.onEvent ?? vi.fn(),
    ...(options.onError !== undefined ? { onError: options.onError } : {}),
    ...(options.onComplete !== undefined ? { onComplete: options.onComplete } : {}),
    ...(options.after !== undefined ? { after: options.after } : {}),
    ...(options.maxReconnects !== undefined ? { maxReconnects: options.maxReconnects } : {}),
    ...(options.reconnectDelayMs !== undefined
      ? { reconnectDelayMs: options.reconnectDelayMs }
      : {}),
  })
  return connections
}

function latestConnection(connections: SseTransportOptions[]): SseTransportOptions {
  const connection = connections[connections.length - 1]
  if (connection === undefined) {
    throw new Error('expected at least one SSE connection')
  }
  return connection
}

const tick = () =>
  new Promise<void>((resolve) => {
    setTimeout(resolve, 5)
  })

describe('SSE contract: documented event sequence', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('delivers meta → delta → usage → tool → done in order and stops after terminal', async () => {
    const onEvent = vi.fn()
    const onComplete = vi.fn()
    const connections = connect({ onEvent, onComplete })
    const transport = latestConnection(connections)

    transport.onMessage({
      data: eventPayload(1, 'meta', {
        messageId: MESSAGE_ID,
        modelAlias: 'deepseek-chat',
        requestId: 'req-1',
      }),
    })
    transport.onMessage({ data: eventPayload(2, 'delta', { text: '你好' }) })
    transport.onMessage({ data: eventPayload(3, 'delta', { text: '，世界' }) })
    transport.onMessage({
      data: eventPayload(4, 'usage', {
        inputTokens: 10,
        outputTokens: 5,
      }),
    })
    transport.onMessage({
      data: eventPayload(5, 'tool', {
        tool: 'context7.query_docs',
        status: 'started',
      }),
    })
    transport.onMessage({
      data: eventPayload(6, 'tool', {
        tool: 'context7.query_docs',
        status: 'succeeded',
      }),
    })
    transport.onMessage({
      data: eventPayload(7, 'done', {
        status: 'completed',
        completedAt: '2026-01-05T09:00:25.000Z',
      }),
    })
    transport.onComplete()

    expect(onEvent.mock.calls.map((call) => (call[0] as ChatRunEvent).type)).toEqual([
      'meta',
      'delta',
      'delta',
      'usage',
      'tool',
      'tool',
      'done',
    ])
    expect(onEvent.mock.calls.map((call) => (call[0] as ChatRunEvent).sequence)).toEqual([
      1, 2, 3, 4, 5, 6, 7,
    ])
    await tick()
    expect(connections).toHaveLength(1)
    expect(onComplete).toHaveBeenCalledTimes(1)
  })

  it('ignores transport-level heartbeat frames and passes heartbeat payloads through', () => {
    const onEvent = vi.fn()
    const connections = connect({ onEvent })
    const transport = latestConnection(connections)

    transport.onMessage({ event: 'heartbeat', data: '' })
    expect(onEvent).not.toHaveBeenCalled()

    transport.onMessage({
      data: eventPayload(1, 'heartbeat', { serverTime: '2026-01-05T09:00:00.000Z' }),
    })
    expect(onEvent).toHaveBeenCalledWith(
      expect.objectContaining({ type: 'heartbeat', sequence: 1 }),
    )
  })

  it('deduplicates replayed sequences and rejects out-of-order schema violations', () => {
    const onEvent = vi.fn()
    const onError = vi.fn()
    const connections = connect({ onEvent, onError })
    const transport = latestConnection(connections)

    const delta = eventPayload(3, 'delta', { text: 'a' })
    transport.onMessage({ data: delta })
    transport.onMessage({ data: delta })
    transport.onMessage({ data: eventPayload(2, 'delta', { text: 'old' }) })
    transport.onMessage({ data: '{"sequence":4,"type":"delta","runId":"x","data":{}}' })

    expect(onEvent).toHaveBeenCalledTimes(1)
    expect(onError).toHaveBeenCalledWith(expect.objectContaining({ message: 'Invalid SSE event' }))
  })

  it('resumes with ?after=<lastSequence> after transport failure', async () => {
    const connections = connect({ maxReconnects: 3, reconnectDelayMs: 0 })
    const first = latestConnection(connections)
    expect(first.url).not.toContain('after=')

    first.onMessage({ data: eventPayload(3, 'delta', { text: 'a' }) })
    first.onMessage({ data: eventPayload(4, 'usage', { inputTokens: 1, outputTokens: 1 }) })
    first.onError(new Error('socket hang up'))
    await tick()

    expect(connections).toHaveLength(2)
    expect(latestConnection(connections).url).toContain('after=4')
  })

  it('honors the initial after cursor for recovery', () => {
    const connections = connect({ after: 41 })
    expect(latestConnection(connections).url).toContain('after=41')
  })

  it('treats error as terminal and does not reconnect', async () => {
    const onComplete = vi.fn()
    const connections = connect({ onComplete, maxReconnects: 3, reconnectDelayMs: 0 })
    const transport = latestConnection(connections)

    transport.onMessage({
      data: eventPayload(9, 'error', {
        code: 'MODEL_UNAVAILABLE',
        message: '模型暂时不可用',
        retryable: true,
      }),
    })
    transport.onComplete()
    await tick()

    expect(connections).toHaveLength(1)
    expect(onComplete).toHaveBeenCalledTimes(1)
  })

  it('fails permanently after exhausting reconnects', async () => {
    const onError = vi.fn()
    const connections = connect({ onError, maxReconnects: 1, reconnectDelayMs: 0 })
    const first = latestConnection(connections)
    first.onError(new Error('down'))
    await tick()
    latestConnection(connections).onError(new Error('down again'))
    await tick()

    expect(connections).toHaveLength(2)
    expect(onError).toHaveBeenCalled()
  })
})
