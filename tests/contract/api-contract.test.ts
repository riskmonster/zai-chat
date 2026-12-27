/**
 * Contract tests: canonical fixtures ↔ docs/api/openapi.yaml ↔ transport chain.
 *
 * Three assertions per endpoint:
 * 1. the fixture envelope validates against the OpenAPI response schema;
 * 2. the generated client + request adapter unwrap it to `fixture.data`;
 * 3. outgoing request bodies validate against the OpenAPI request schema.
 */

import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { audioApi } from '@/shared/api/audio'
import { authApi } from '@/shared/auth/auth-api'
import { chatApi } from '@/shared/api/chat'
import { corpusApi } from '@/shared/api/corpus/corpus-api'
import { configureApiClient, resetApiClientConfiguration } from '@/shared/api/openapi-request'
import { skillsApi } from '@/shared/api/skills'
import { usersApi } from '@/shared/api/users'

import { validatePayload, type PayloadLocation } from './openapi'

const testsDir = path.dirname(fileURLToPath(import.meta.url))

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

interface RequestOptions {
  url: string
  method?: string
  data?: unknown
  header?: Record<string, string>
}

const { requestMock, uploadFileMock } = vi.hoisted(() => ({
  requestMock: vi.fn<
    (options: RequestOptions) => Promise<{
      statusCode: number
      header: Record<string, string>
      data: unknown
    }>
  >(),
  uploadFileMock: vi.fn<
    (options: {
      url: string
      filePath: string
      name: string
      header?: Record<string, string>
      formData?: Record<string, string>
      timeout?: number
    }) => Promise<{
      statusCode: number
      header?: Record<string, string>
      data: string
    }>
  >(),
}))

vi.mock('@tarojs/taro', () => ({
  default: {
    request: requestMock,
    uploadFile: uploadFileMock,
  },
}))

const CONVERSATION_ID = '1b2c3d4e-5f60-4a7b-8c9d-0e1f2a3b4c5d'
const RUN_ID = 'a4b5c6d7-e8f9-4d6e-9f7a-91a2b3c4d5e6'

interface ContractCase {
  name: string
  fixture: string
  location: PayloadLocation
  statusCode: number
  invoke: () => Promise<unknown>
}

const cases: ContractCase[] = [
  {
    name: 'wxLogin',
    fixture: 'auth-login',
    location: { path: '/api/v1/auth/wx-login', method: 'post', direction: 'response' },
    statusCode: 200,
    invoke: () => authApi.login('wx-code-fixture', '1.0.0'),
  },
  {
    name: 'getCurrentUser',
    fixture: 'user-me',
    location: { path: '/api/v1/users/me', method: 'get', direction: 'response' },
    statusCode: 200,
    invoke: () => usersApi.getMe(),
  },
  {
    name: 'listConversations',
    fixture: 'conversations-list',
    location: { path: '/api/v1/conversations', method: 'get', direction: 'response' },
    statusCode: 200,
    invoke: () => chatApi.listConversations(),
  },
  {
    name: 'getConversation',
    fixture: 'conversation-detail',
    location: {
      path: '/api/v1/conversations/{conversationId}',
      method: 'get',
      direction: 'response',
    },
    statusCode: 200,
    invoke: () => chatApi.getConversation(CONVERSATION_ID),
  },
  {
    name: 'listMessages',
    fixture: 'messages-list',
    location: {
      path: '/api/v1/conversations/{conversationId}/messages',
      method: 'get',
      direction: 'response',
    },
    statusCode: 200,
    invoke: () => chatApi.listMessages({ conversationId: CONVERSATION_ID }),
  },
  {
    name: 'submitMessage',
    fixture: 'message-send',
    location: {
      path: '/api/v1/conversations/{conversationId}/messages',
      method: 'post',
      status: '201',
      direction: 'response',
    },
    statusCode: 201,
    invoke: () =>
      chatApi.sendMessage({
        conversationId: CONVERSATION_ID,
        clientMessageId: '550e8400-e29b-41d4-a716-446655440000',
        text: '那预算 1000 以内呢？',
        skillId: 'wear',
        subSkillId: 'wear-commute',
      }),
  },
  {
    name: 'getRun',
    fixture: 'run-detail',
    location: { path: '/api/v1/runs/{runId}', method: 'get', direction: 'response' },
    statusCode: 200,
    invoke: () => chatApi.getRun(RUN_ID),
  },
  {
    name: 'listSkills',
    fixture: 'skills-list',
    location: { path: '/api/v1/skills', method: 'get', direction: 'response' },
    statusCode: 200,
    invoke: () => skillsApi.listSkills(),
  },
  {
    name: 'getCorpusCatalog',
    fixture: 'corpus-catalog',
    location: {
      path: '/api/v1/corpus/catalog',
      method: 'get',
      direction: 'response',
    },
    statusCode: 200,
    invoke: () => corpusApi.getCatalog(),
  },
]

describe('API contract: fixtures conform to openapi.yaml and survive the transport chain', () => {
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

  for (const contractCase of cases) {
    it(`${contractCase.name}: fixture validates against response schema`, async () => {
      const fixture = loadFixture(contractCase.fixture)
      const result = await validatePayload(fixture, contractCase.location)
      expect(result.errors).toEqual([])
      expect(result.valid).toBe(true)
    })

    it(`${contractCase.name}: transport unwraps fixture.data`, async () => {
      const fixture = loadFixture(contractCase.fixture)
      requestMock.mockResolvedValue({
        statusCode: contractCase.statusCode,
        header: {},
        data: fixture,
      })

      const data = await contractCase.invoke()
      expect(data).toEqual(fixture.data)
    })
  }
})

describe('API contract: outgoing request bodies conform to openapi.yaml', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    configureApiClient({
      baseUrl: 'https://api.contract.test',
      getAccessToken: () => 'fixture-token',
      onUnauthorized: vi.fn(),
    })
    requestMock.mockResolvedValue({
      statusCode: 200,
      header: {},
      data: {
        code: 0,
        message: 'ok',
        requestId: 'req_ok',
        data: {
          accessToken: 'fixture-access-token',
          accessTokenExpiresIn: 900,
          refreshToken: 'fixture-refresh-token',
          refreshTokenExpiresIn: 2_592_000,
          user: {
            id: '7c9e6679-7425-40de-944b-e07fc1f90ae6',
            nickname: '契约测试用户',
            avatarUrl: null,
            status: 'active',
            createdAt: '2026-01-05T08:30:00.000Z',
          },
        },
      },
    })
  })

  afterEach(() => {
    resetApiClientConfiguration()
  })

  it('wxLogin sends WxLoginRequest shape', async () => {
    await authApi.login('wx-code-fixture', '1.0.0')
    const body = requestMock.mock.calls[0]?.[0].data
    const result = await validatePayload(body, {
      path: '/api/v1/auth/wx-login',
      method: 'post',
      direction: 'request',
    })
    expect(result.errors).toEqual([])
  })

  it('submitMessage sends SendMessageRequest shape with skill fields', async () => {
    await chatApi.sendMessage({
      conversationId: CONVERSATION_ID,
      clientMessageId: '550e8400-e29b-41d4-a716-446655440000',
      text: '你好',
      skillId: 'wear',
      subSkillId: 'wear-commute',
      params: { occasion: 'commute' },
    })
    const body = requestMock.mock.calls[0]?.[0].data
    const result = await validatePayload(body, {
      path: '/api/v1/conversations/{conversationId}/messages',
      method: 'post',
      direction: 'request',
    })
    expect(result.errors).toEqual([])
  })

  it('listMessages serializes cursor/limit as query params', async () => {
    await chatApi.listMessages({
      conversationId: CONVERSATION_ID,
      cursor: 'cursor_abc',
      limit: 20,
    })
    const url = requestMock.mock.calls[0]?.[0].url ?? ''
    expect(url).toContain('/api/v1/conversations/')
    expect(url).toContain('/messages')
    expect(url).toContain('cursor=cursor_abc')
    expect(url).toContain('limit=20')
  })
})

describe('API contract: audio transcription upload', () => {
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

  it('transcription fixture validates against response schema', async () => {
    const fixture = loadFixture('audio-transcription')
    const result = await validatePayload(fixture, {
      path: '/api/v1/audio/transcriptions',
      method: 'post',
      direction: 'response',
    })
    expect(result.errors).toEqual([])
    expect(result.valid).toBe(true)
  })

  it('audioApi.transcribe uploads the file and unwraps data.text', async () => {
    const fixture = loadFixture('audio-transcription')
    uploadFileMock.mockResolvedValue({
      statusCode: 200,
      header: {},
      data: JSON.stringify(fixture),
    })

    const text = await audioApi.transcribe('/tmp/voice-message.mp3')

    expect(text).toBe('今天天气怎么样')
    const call = uploadFileMock.mock.calls[0]?.[0]
    expect(call?.url).toBe('https://api.contract.test/api/v1/audio/transcriptions')
    expect(call?.name).toBe('file')
    expect(call?.filePath).toBe('/tmp/voice-message.mp3')
    expect(call?.header?.Authorization).toBe('Bearer fixture-token')
  })
})
