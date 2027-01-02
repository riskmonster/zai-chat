/**
 * Contract tests: mocked backend return chain for a cascade-form chat answer.
 *
 * Replays one full question chain against the contract:
 *   1. `submitMessage` accepted (user message + pending assistant + run id)
 *   2. SSE stream meta → delta → tool → done
 *   3. final `GET messages` snapshot whose assistant content is a `form`
 *      carrying a `cascade` field with multi-level options
 * and proves the cascade field survives DTO→domain mapping into the
 * `ChatRender` form model the chat area renders inline.
 */

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { describe, expect, it, vi } from 'vitest'

import type { MessagePageDto, SendMessageAcceptedDto } from '@/shared/api/chat'
import { toMessagePage, toSendMessageAccepted } from '@/pages/chat/services/chat-mapper'
import { messageContentToText, toMessageRender } from '@/pages/chat/models/chat-types'
import type { MessageContent } from '@/pages/chat/models/chat-types'
import { toChatMessageViews } from '@/pages/chat/models/chat-view-model'

import { validatePayload } from './openapi'

vi.mock('@/shared/api/sse', () => ({
  streamSse: vi.fn(),
}))
vi.mock('@/shared/api/openapi-request', () => ({
  getConfiguredAccessToken: () => 'fixture-token',
}))

const { parseChatRunEvent } = await import('@/pages/chat/services/chat-stream.service')

const testsDir = path.dirname(fileURLToPath(import.meta.url))

interface FixtureEnvelope {
  data: unknown
}

function loadFixtureData(name: string): unknown {
  const raw = readFileSync(path.join(testsDir, 'fixtures', `${name}.json`), 'utf8')
  return (JSON.parse(raw) as FixtureEnvelope).data
}

function requireFormContent(
  page: ReturnType<typeof toMessagePage>,
): Extract<MessageContent, { type: 'form' }> {
  const content = page.items[0]?.content
  if (content?.type !== 'form') {
    throw new Error('expected a form message in the cascade fixture')
  }
  return content
}

function sseEvent(sequence: number, type: string, data: Record<string, unknown>): string {
  return JSON.stringify({
    sequence,
    type,
    runId: 'a4b5c6d7-e8f9-4d6e-9f7a-91a2b3c4d5e6',
    messageId: '93a4b5c6-d7e8-4c5d-8e6f-8091a2b3c4d5',
    data,
  })
}

describe('cascade chat chain contract', () => {
  it('cascade-form message fixture validates against the messages response schema', async () => {
    const fixture = readFileSync(
      path.join(testsDir, 'fixtures', 'message-form-cascade.json'),
      'utf8',
    )
    const result = await validatePayload(JSON.parse(fixture), {
      path: '/api/v1/conversations/{conversationId}/messages',
      method: 'get',
      direction: 'response',
    })
    expect(result.valid).toBe(true)
    expect(result.errors).toEqual([])
  })

  it('starts the chain with a submitMessage accepted payload', () => {
    const accepted = toSendMessageAccepted(
      loadFixtureData('message-send') as SendMessageAcceptedDto,
    )
    expect(accepted.runId).toBe('a4b5c6d7-e8f9-4d6e-9f7a-91a2b3c4d5e6')
    expect(accepted.assistantMessageId).toBe('93a4b5c6-d7e8-4c5d-8e6f-8091a2b3c4d5')
  })

  it('replays the documented SSE sequence up to done', () => {
    const events = [
      sseEvent(1, 'meta', {
        messageId: '93a4b5c6-d7e8-4c5d-8e6f-8091a2b3c4d5',
        modelAlias: 'deepseek-chat',
        requestId: 'req-1',
      }),
      sseEvent(2, 'delta', { text: '请先选择语言' }),
      sseEvent(3, 'tool', { tool: 'context7.query_docs', status: 'started' }),
      sseEvent(4, 'tool', { tool: 'context7.query_docs', status: 'succeeded' }),
      sseEvent(5, 'done', { status: 'completed', completedAt: '2026-01-05T09:12:30.000Z' }),
    ]

    expect(events.map((event) => parseChatRunEvent(event).type)).toEqual([
      'meta',
      'delta',
      'tool',
      'tool',
      'done',
    ])
  })

  it('maps the final form content with a multi-level cascade field intact', () => {
    const page = toMessagePage(loadFixtureData('message-form-cascade') as MessagePageDto)
    const form = requireFormContent(page)

    expect(form.result.title).toBe('选择问答范围')
    expect(form.result.fields).toHaveLength(2)
    const cascade = form.result.fields[0]
    expect(cascade?.type).toBe('cascade')
    expect(cascade?.levels?.map((level) => level.key)).toEqual(['lang', 'discipline', 'document'])
    expect(cascade?.levels?.[1]?.optionsFrom).toBe('corpus.disciplines')
    expect(form.result.fields[1]?.type).toBe('select')
    expect(messageContentToText(form)).toContain('语言 / 学科 / 文献')
  })

  it('resolves the cascade form into a ChatRender form for the chat area', () => {
    const page = toMessagePage(loadFixtureData('message-form-cascade') as MessagePageDto)
    const view = toMessageRender(requireFormContent(page))

    expect(view.kind).toBe('form')
    if (view.kind !== 'form') {
      throw new Error('expected form render')
    }
    expect(view.fields[0]?.type).toBe('cascade')
    expect(view.fields[0]?.levels).toHaveLength(3)

    const views = toChatMessageViews(page.items)
    const assistant = views.find((view) => view.role === 'assistant')
    expect(assistant?.render).toEqual(view)
    expect(assistant?.isStreaming).toBe(false)
    expect(assistant?.isThinking).toBe(false)
  })
})
