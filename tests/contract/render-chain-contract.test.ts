/**
 * Contract tests: real backend literature → message render chain.
 *
 * The fixture `message-guide-fulltext.json` is generated from the medrag
 * corpus: every rag_chunk of
 * `japan/guidelines/儿科学/日本小児神経学会_熱性けいれん（熱性発作）診療ガイドライン2023_01_発刊にあたって等.pdf`
 * assembled in chunk order into a single assistant `markdown` message —
 * the shape a complete-literature answer persists as.
 *
 * The suite proves the render chain preserves the complete document:
 * OpenAPI envelope → transport unwrap → DTO→domain mapper → ChatRender
 * model → Markdown model. Any truncation, re-encoding, or type collapse
 * anywhere in that chain fails here.
 */

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { chatApi } from '@/shared/api/chat'
import type { MessagePageDto } from '@/shared/api/chat'
import { configureApiClient, resetApiClientConfiguration } from '@/shared/api/openapi-request'
import { toMarkdownModel } from '@/shared/ui/markdown/models/markdown.model'
import { toMessagePage } from '@/pages/chat/services/chat-mapper'
import { messageContentToText, toMessageRender } from '@/pages/chat/models/chat-types'
import { toChatMessageViews } from '@/pages/chat/models/chat-view-model'

import { validatePayload } from './openapi'

const testsDir = path.dirname(fileURLToPath(import.meta.url))
const CONVERSATION_ID = '1b2c3d4e-5f60-4a7b-8c9d-0e1f2a3b4c5d'

interface FixtureEnvelope {
  code: number
  message: string
  requestId: string
  data: unknown
}

function loadFixture(name: string): FixtureEnvelope {
  const raw = readFileSync(path.join(testsDir, 'fixtures', `${name}.json`), 'utf8')
  return JSON.parse(raw) as FixtureEnvelope
}

function assistantMarkdownText(fixture: FixtureEnvelope): string {
  const page = toMessagePage(fixture.data as MessagePageDto)
  const message = page.items.find((item) => item.role === 'assistant')
  if (message?.content.type !== 'markdown') {
    throw new Error('expected an assistant markdown message in fixture')
  }
  return message.content.result.text
}

const { requestMock } = vi.hoisted(() => ({
  requestMock: vi.fn<
    () => Promise<{
      statusCode: number
      header: Record<string, string>
      data: unknown
    }>
  >(),
}))

vi.mock('@tarojs/taro', () => ({
  default: {
    request: requestMock,
  },
}))

describe('render chain contract: complete medical guideline literature', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    configureApiClient({
      baseUrl: 'https://api.contract.test',
      getAccessToken: () => 'fixture-token',
      onUnauthorized: vi.fn(),
    })
  })

  afterEach(() => {
    resetApiClientConfiguration()
  })

  it('fixture envelope validates against the messages response schema', async () => {
    const fixture = loadFixture('message-guide-fulltext')
    const result = await validatePayload(fixture, {
      path: '/api/v1/conversations/{conversationId}/messages',
      method: 'get',
      direction: 'response',
    })
    expect(result.errors).toEqual([])
    expect(result.valid).toBe(true)
  })

  it('transport unwraps the full document without data loss', async () => {
    const fixture = loadFixture('message-guide-fulltext')
    requestMock.mockResolvedValue({
      statusCode: 200,
      header: {},
      data: fixture,
    })

    const page = await chatApi.listMessages({ conversationId: CONVERSATION_ID })
    expect(page).toEqual(fixture.data)

    const sourceText = assistantMarkdownText(fixture)
    expect(sourceText.length).toBeGreaterThan(15000)
    expect(sourceText).toContain('熱性けいれん')
    expect(sourceText).toContain('GRADE')
  })

  it('DTO→domain mapper keeps the markdown content type and full text', () => {
    const fixture = loadFixture('message-guide-fulltext')
    const page = toMessagePage(fixture.data as MessagePageDto)

    const assistant = page.items.find((message) => message.role === 'assistant')
    expect(assistant?.content.type).toBe('markdown')
    if (assistant?.content.type !== 'markdown') {
      throw new Error('expected markdown content')
    }
    const sourceText = assistantMarkdownText(fixture)
    expect(assistant.content.result.text).toBe(sourceText)
    expect(messageContentToText(assistant.content)).toBe(sourceText)
  })

  it('ChatRender model resolves to a single markdown render with identical text', () => {
    const fixture = loadFixture('message-guide-fulltext')
    const page = toMessagePage(fixture.data as MessagePageDto)
    const assistant = page.items.find((message) => message.role === 'assistant')
    if (assistant === undefined) {
      throw new Error('expected assistant message')
    }

    const sourceText = assistantMarkdownText(fixture)
    const expectedRender = { kind: 'markdown', text: sourceText } as const
    expect(toMessageRender(assistant.content)).toEqual(expectedRender)

    const views = toChatMessageViews(page.items)
    const view = views.find((item) => item.role === 'assistant')
    expect(view?.render).toEqual(expectedRender)
    expect(view?.isStreaming).toBe(false)
  })

  it('Markdown model carries the complete text into the renderer props', () => {
    const fixture = loadFixture('message-guide-fulltext')
    const sourceText = assistantMarkdownText(fixture)

    const settled = toMarkdownModel({ text: sourceText })
    expect(settled.text).toBe(sourceText)
    expect(settled.isStreaming).toBe(false)

    const streaming = toMarkdownModel({ text: sourceText, isStreaming: true })
    expect(streaming.text).toBe(sourceText)
    expect(streaming.isStreaming).toBe(true)
  })
})
