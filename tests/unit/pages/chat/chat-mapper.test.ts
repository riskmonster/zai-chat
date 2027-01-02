import { describe, expect, it } from 'vitest'

import { toConversation, toMessage, toRun } from '@/pages/chat/services/chat-mapper'

describe('chat mappers', () => {
  it('maps generated conversation DTOs without leaking transport-only state', () => {
    const conversation = toConversation({
      id: 'conversation-1',
      title: '测试会话',
      lastMessagePreview: '你好',
      lastMessageAt: '2026-11-07T10:00:00.000Z',
      createdAt: '2026-11-07T09:00:00.000Z',
      updatedAt: '2026-11-07T10:00:00.000Z',
    })

    expect(conversation).toEqual({
      id: 'conversation-1',
      title: '测试会话',
      lastMessagePreview: '你好',
      lastMessageAt: '2026-11-07T10:00:00.000Z',
      createdAt: '2026-11-07T09:00:00.000Z',
      updatedAt: '2026-11-07T10:00:00.000Z',
    })
  })

  it('maps nested message content into domain content', () => {
    const message = toMessage({
      id: 'message-1',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: { type: 'text', text: '回答' },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
      completedAt: '2026-11-07T10:00:01.000Z',
    })

    expect(message.content).toEqual({ type: 'text', text: '回答' })
    expect(message.completedAt).toBe('2026-11-07T10:00:01.000Z')
  })

  it('maps blocks message content into structured blocks', () => {
    const message = toMessage({
      id: 'message-blocks',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: {
        type: 'blocks',
        result: {
          blocks: [
            { type: 'markdown', text: '你好' },
            { type: 'card', title: '卡片', body: '正文' },
            { type: 'list', items: ['a', 'b'] },
            { type: 'table', columns: ['列1', '列2'], rows: [['x', 'y']] },
          ],
        },
      },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(message.content).toEqual({
      type: 'blocks',
      result: {
        blocks: [
          { type: 'markdown', text: '你好' },
          { type: 'card', title: '卡片', body: '正文' },
          { type: 'list', items: ['a', 'b'] },
          { type: 'table', columns: ['列1', '列2'], rows: [['x', 'y']] },
        ],
      },
    })
  })

  it('drops invalid blocks and falls back for unknown content', () => {
    const message = toMessage({
      id: 'message-bad',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: {
        type: 'blocks',
        result: {
          blocks: [
            { type: 'markdown', text: '保留' },
            { type: 'unknown', text: '丢弃' },
            { type: 'list', items: [1, 2] },
          ],
        },
      },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(message.content).toEqual({
      type: 'blocks',
      result: { blocks: [{ type: 'markdown', text: '保留' }] },
    })

    const fallback = toMessage({
      id: 'message-fallback',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: { type: 'mystery' },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })
    expect(fallback.content).toEqual({ type: 'text', text: '' })
  })

  it('maps markdown envelope content', () => {
    const message = toMessage({
      id: 'message-md',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: { type: 'markdown', result: { text: '你好' } },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(message.content).toEqual({
      type: 'markdown',
      result: { text: '你好' },
    })
  })

  it('maps table envelope content', () => {
    const message = toMessage({
      id: 'message-table',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: {
        type: 'table',
        result: { columns: ['列1'], rows: [['x'], ['y']] },
      },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(message.content).toEqual({
      type: 'table',
      result: { columns: ['列1'], rows: [['x'], ['y']] },
    })
  })

  it('maps form envelope content and drops invalid fields', () => {
    const message = toMessage({
      id: 'message-form',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: {
        type: 'form',
        result: {
          title: '偏好',
          submitLabel: '提交',
          fields: [
            { key: 'level', label: '水平', type: 'select', required: true, options: ['初级'] },
            { key: 'bad', label: 1 },
          ],
        },
      },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(message.content).toEqual({ type: 'text', text: '' })

    const valid = toMessage({
      id: 'message-form-ok',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: {
        type: 'form',
        result: {
          title: '偏好',
          fields: [{ key: 'level', label: '水平', type: 'select', options: ['初级', '高级'] }],
        },
      },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(valid.content).toEqual({
      type: 'form',
      result: {
        title: '偏好',
        fields: [
          {
            key: 'level',
            label: '水平',
            type: 'select',
            required: false,
            options: ['初级', '高级'],
          },
        ],
      },
    })
  })

  it('maps cascade form fields with levels and envelope suggestions', () => {
    const message = toMessage({
      id: 'message-cascade',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: {
        type: 'form',
        suggestions: ['继续追问', '换个学科'],
        result: {
          title: '选择问答范围',
          fields: [
            {
              key: 'scope',
              label: '语言 / 学科 / 文献',
              type: 'cascade',
              required: true,
              levels: [
                { key: 'lang', label: '语言', options: ['中文', '日本語'] },
                { key: 'discipline', label: '学科', optionsFrom: 'corpus.disciplines' },
                {
                  key: 'document',
                  label: '文献',
                  options: ['综合检索（不限定单一文献）'],
                  optionsFrom: 'corpus.documents',
                },
              ],
            },
            {
              key: 'depth',
              label: '深度',
              type: 'select',
              required: true,
              options: ['简明速览'],
            },
          ],
        },
      },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(message.suggestions).toEqual(['继续追问', '换个学科'])
    expect(message.content).toEqual({
      type: 'form',
      result: {
        title: '选择问答范围',
        fields: [
          {
            key: 'scope',
            label: '语言 / 学科 / 文献',
            type: 'cascade',
            required: true,
            levels: [
              { key: 'lang', label: '语言', options: ['中文', '日本語'] },
              { key: 'discipline', label: '学科', optionsFrom: 'corpus.disciplines' },
              {
                key: 'document',
                label: '文献',
                options: ['综合检索（不限定单一文献）'],
                optionsFrom: 'corpus.documents',
              },
            ],
          },
          {
            key: 'depth',
            label: '深度',
            type: 'select',
            required: true,
            options: ['简明速览'],
          },
        ],
      },
    })
  })

  it('drops malformed cascade levels and falls back', () => {
    const message = toMessage({
      id: 'message-bad-cascade',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: {
        type: 'form',
        result: {
          fields: [
            {
              key: 'scope',
              label: '范围',
              type: 'cascade',
              levels: [{ key: 'lang' }],
            },
          ],
        },
      },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(message.content).toEqual({ type: 'text', text: '' })
  })

  it('drops invalid table payloads and falls back', () => {
    const message = toMessage({
      id: 'message-bad-table',
      conversationId: 'conversation-1',
      role: 'assistant',
      content: { type: 'table', result: { columns: 'oops' } },
      status: 'completed',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(message.content).toEqual({ type: 'text', text: '' })
  })

  it('maps run snapshots used for stream reconciliation', () => {
    const run = toRun({
      id: 'run-1',
      conversationId: 'conversation-1',
      userMessageId: 'user-1',
      assistantMessageId: 'assistant-1',
      status: 'streaming',
      modelAlias: 'default',
      createdAt: '2026-11-07T10:00:00.000Z',
    })

    expect(run.status).toBe('streaming')
    expect(run.modelAlias).toBe('default')
  })
})
