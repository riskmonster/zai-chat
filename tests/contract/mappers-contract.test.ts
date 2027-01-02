/**
 * Contract tests: canonical DTO fixtures → domain mapping.
 *
 * The api-contract suite proves fixtures match openapi.yaml and survive the
 * transport unwrap; this suite proves the DTO→domain mappers translate every
 * contract content type — including explicit JSON nulls the backend emits for
 * absent optionals — into the shapes the UI consumes.
 */

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type {
  ConversationDto,
  ConversationPageDto,
  MessagePageDto,
  RunDto,
  SendMessageAcceptedDto,
} from '@/shared/api/chat'
import {
  toConversation,
  toConversationPage,
  toMessagePage,
  toRun,
  toSendMessageAccepted,
} from '@/pages/chat/services/chat-mapper'
import { messageContentToText, toMessageRender } from '@/pages/chat/models/chat-types'
import type { MessageContent } from '@/pages/chat/models/chat-types'
import { toChatMessageViews } from '@/pages/chat/models/chat-view-model'
import { configureApiClient, resetApiClientConfiguration } from '@/shared/api/openapi-request'
import { fetchSkillCatalog } from '@/shared/skills/skill-catalog.service'

const testsDir = path.dirname(fileURLToPath(import.meta.url))

interface FixtureEnvelope {
  data: unknown
}

function loadFixtureData(name: string): unknown {
  const raw = readFileSync(path.join(testsDir, 'fixtures', `${name}.json`), 'utf8')
  return (JSON.parse(raw) as FixtureEnvelope).data
}

function requireContent(page: ReturnType<typeof toMessagePage>, index: number): MessageContent {
  const content = page.items[index]?.content
  if (content === undefined) {
    throw new Error(`missing message content at index ${String(index)}`)
  }
  return content
}

describe('mapper contract: conversation fixtures', () => {
  it('maps conversation page with explicit nulls dropped from the domain model', () => {
    const page = toConversationPage(loadFixtureData('conversations-list') as ConversationPageDto)

    expect(page.items).toHaveLength(2)
    expect(page.items[0]).toMatchObject({
      id: '1b2c3d4e-5f60-4a7b-8c9d-0e1f2a3b4c5d',
      skillId: 'wear',
      subSkillId: 'wear-commute',
    })
    const plain = page.items[1]
    expect(plain).toBeDefined()
    expect(plain?.skillId).toBeUndefined()
    expect(plain?.subSkillId).toBeUndefined()
    expect(plain?.lastMessagePreview).toBeUndefined()
    expect(plain?.lastMessageAt).toBeUndefined()
    expect(page.nextCursor).toBe('cursor_fixture_002')
  })

  it('maps conversation detail including bound skill context', () => {
    const conversation = toConversation(loadFixtureData('conversation-detail') as ConversationDto)
    expect(conversation.skillId).toBe('wear')
    expect(conversation.subSkillId).toBe('wear-commute')
  })
})

describe('mapper contract: message content envelope variants', () => {
  it('maps every persisted content type into domain content and render models', () => {
    const page = toMessagePage(loadFixtureData('messages-list') as MessagePageDto)

    expect(page.items.map((message) => message.content.type)).toEqual([
      'text',
      'markdown',
      'table',
      'form',
      'blocks',
    ])
    expect(page.nextCursor).toBeUndefined()

    const markdown = requireContent(page, 1)
    expect(toMessageRender(markdown)).toBeDefined()

    const table = requireContent(page, 2)
    expect(table.type).toBe('table')
    expect(messageContentToText(table)).toContain('风衣')

    const form = requireContent(page, 3)
    if (form.type !== 'form') {
      throw new Error('expected form content')
    }
    expect(form.result.fields.map((field) => field.key)).toEqual(['budget', 'style'])
    expect(form.result.fields[1]?.options).toEqual(['简约', '通勤'])

    const blocks = requireContent(page, 4)
    if (blocks.type !== 'blocks') {
      throw new Error('expected blocks content')
    }
    expect(blocks.result.blocks.map((block) => block.type)).toEqual([
      'markdown',
      'card',
      'list',
      'table',
      'source',
    ])
  })

  it('keeps form fields whose optional options arrive as explicit null', () => {
    const page = toMessagePage(loadFixtureData('messages-list') as MessagePageDto)
    const form = requireContent(page, 3)
    if (form.type !== 'form') {
      throw new Error('expected form content')
    }
    // `budget` arrives with `options: null` (backend emits explicit nulls);
    // the field must survive mapping instead of dropping the whole form.
    expect(form.result.fields).toHaveLength(2)
    expect(form.result.fields[0]?.options).toBeUndefined()
  })

  it('produces chat message views without thinking flags for completed messages', () => {
    const page = toMessagePage(loadFixtureData('messages-list') as MessagePageDto)
    const views = toChatMessageViews(page.items)
    expect(views).toHaveLength(5)
    expect(views.every((view) => !view.isThinking)).toBe(true)
  })
})

describe('mapper contract: run and send-message fixtures', () => {
  it('maps send-message accepted payload', () => {
    const accepted = toSendMessageAccepted(
      loadFixtureData('message-send') as SendMessageAcceptedDto,
    )
    expect(accepted.runId).toBe('a4b5c6d7-e8f9-4d6e-9f7a-91a2b3c4d5e6')
    expect(accepted.assistantMessageId).toBe('93a4b5c6-d7e8-4c5d-8e6f-8091a2b3c4d5')
    expect(accepted.userMessage.content).toEqual({
      type: 'text',
      text: '那预算 1000 以内呢？',
    })
    expect(accepted.userMessage.errorCode).toBeUndefined()
  })

  it('maps run snapshot with nullable errorCode/completedAt', () => {
    const run = toRun(loadFixtureData('run-detail') as RunDto)
    expect(run.status).toBe('completed')
    expect(run.errorCode).toBeUndefined()
    expect(run.completedAt).toBe('2026-01-05T09:13:25.000Z')
  })
})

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

describe('mapper contract: skill catalog fixture', () => {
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

  it('maps SkillList DTO into ChatSkill domain entries with sub-skills', async () => {
    const fixture = JSON.parse(
      readFileSync(path.join(testsDir, 'fixtures', 'skills-list.json'), 'utf8'),
    ) as { data: unknown }
    requestMock.mockResolvedValue({
      statusCode: 200,
      header: {},
      data: fixture,
    })

    const catalog = await fetchSkillCatalog()
    expect(catalog.map((skill) => skill.id)).toEqual(['wear', 'chat'])
    const wear = catalog[0]
    expect(wear?.subSkills.map((sub) => sub.id)).toEqual(['wear-commute'])
    expect(wear?.suggestions).toEqual(['通勤穿搭', '约会穿搭'])
    expect(wear?.guide?.title).toBe('穿搭助手')
    expect(wear?.guide?.steps).toHaveLength(3)
    expect(wear?.guide?.ctaLabel).toBe('开始搭配')
    expect(catalog[1]?.guide).toBeUndefined()
  })
})
