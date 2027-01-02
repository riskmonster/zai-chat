/**
 * Contract tests: valibot SSE schema stays aligned with
 * `docs/api/sse-event.schema.json` on the behaviors the client relies on —
 * event-type enum, required fields, unknown-field rejection and sequence
 * lower bound.
 */

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { describe, expect, it, vi } from 'vitest'

const testsDir = path.dirname(fileURLToPath(import.meta.url))
const schemaPath = path.resolve(testsDir, '..', '..', 'docs', 'api', 'sse-event.schema.json')

vi.mock('@/shared/api/sse', () => ({
  streamSse: vi.fn(),
}))
vi.mock('@/shared/api/openapi-request', () => ({
  getConfiguredAccessToken: () => 'fixture-token',
}))

const { parseChatRunEvent } = await import('@/pages/chat/services/chat-stream.service')

interface SseEventSchema {
  properties: {
    type: { enum: string[] }
    sequence: { minimum: number }
  }
}

function loadSchema(): SseEventSchema {
  return JSON.parse(readFileSync(schemaPath, 'utf8')) as SseEventSchema
}

function eventPayload(type: string, data: Record<string, unknown>): string {
  return JSON.stringify({ sequence: 1, type, runId: 'run-1', data })
}

describe('SSE schema parity', () => {
  it('accepts every documented event type and rejects unknown types', () => {
    const schema = loadSchema()
    const payloads: Record<string, Record<string, unknown>> = {
      meta: { messageId: 'msg-1', modelAlias: 'model', requestId: 'req-1' },
      delta: { text: '你好' },
      usage: { inputTokens: 1, outputTokens: 1 },
      tool: { tool: 'context7.query_docs', status: 'started' },
      done: { status: 'completed', completedAt: '2026-01-05T09:00:00.000Z' },
      error: { code: 'MODEL_UNAVAILABLE', message: '模型不可用', retryable: true },
      heartbeat: { serverTime: '2026-01-05T09:00:00.000Z' },
    }

    for (const type of schema.properties.type.enum) {
      const payload = payloads[type]
      if (payload === undefined) {
        throw new Error(`missing fixture for ${type}`)
      }
      expect(parseChatRunEvent(eventPayload(type, payload))).toMatchObject({ type })
    }

    expect(() => parseChatRunEvent(eventPayload('bogus', {}))).toThrow('Invalid SSE event')
  })

  it('rejects a missing required top-level field', () => {
    expect(() =>
      parseChatRunEvent(JSON.stringify({ sequence: 1, type: 'delta', runId: 'run-1' })),
    ).toThrow('Invalid SSE event')
  })

  it('rejects unknown top-level fields', () => {
    expect(() =>
      parseChatRunEvent(
        JSON.stringify({
          sequence: 1,
          type: 'delta',
          runId: 'run-1',
          data: { text: 'x' },
          extra: 1,
        }),
      ),
    ).toThrow('Invalid SSE event')
  })

  it('rejects unknown data fields', () => {
    expect(() =>
      parseChatRunEvent(
        JSON.stringify({
          sequence: 1,
          type: 'delta',
          runId: 'run-1',
          data: { text: 'x', extra: 1 },
        }),
      ),
    ).toThrow('Invalid SSE event')
  })

  it('enforces the sequence lower bound', () => {
    const schema = loadSchema()
    expect(schema.properties.sequence.minimum).toBe(1)
    expect(() =>
      parseChatRunEvent(
        JSON.stringify({ sequence: 0, type: 'delta', runId: 'run-1', data: { text: 'x' } }),
      ),
    ).toThrow('Invalid SSE event')
  })
})
