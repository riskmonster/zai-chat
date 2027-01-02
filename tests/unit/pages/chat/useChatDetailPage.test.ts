import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useChatDetailPage } from '@/pages/chat/hooks/useChatDetailPage'
import { useSkillCatalogStore } from '@/shared/skills/skill-catalog.store'
import type { ChatFormSchema } from '@/shared/ui/chat/form/models/chat-form.model'

const USER_ID = '11111111-1111-4111-8111-111111111111'

const { controllerMock, detailModel, routerParams, didShowCallbackRef, getEntryFormMock } =
  vi.hoisted(() => {
    const detailModel: {
      conversationId: string | null
      messages: unknown[]
      runPhase: 'idle'
      runError: null
      messageError: null
      messagePhase: 'empty'
      canRetry: boolean
      shouldShowRunRetry: boolean
      isRunToolActive: boolean
    } = {
      conversationId: 'conv-1',
      messages: [],
      runPhase: 'idle',
      runError: null,
      messageError: null,
      messagePhase: 'empty',
      canRetry: false,
      shouldShowRunRetry: false,
      isRunToolActive: false,
    }
    const routerParams: Record<string, string | undefined> = {}
    return {
      didShowCallbackRef: { current: undefined as undefined | (() => void) },
      controllerMock: {
        openConversation: vi.fn(),
        startNewConversation: vi.fn(),
        loadMessages: vi.fn(),
        retryGeneration: vi.fn(),
        sendText: vi.fn(),
        stopGeneration: vi.fn(),
      },
      detailModel,
      routerParams,
      getEntryFormMock: vi.fn<() => Promise<ChatFormSchema | undefined>>(() =>
        Promise.resolve(undefined),
      ),
    }
  })

vi.mock('tarojs-router-next', () => ({
  NavigateType: {
    navigateTo: 'navigateTo',
    redirectTo: 'redirectTo',
    reLaunch: 'reLaunch',
    switchTab: 'switchTab',
  },
  Router: {
    navigate: vi.fn(),
    toLogin: vi.fn(),
    toChat: vi.fn(),
    getParams: () => routerParams,
  },
}))

vi.mock('@tarojs/taro', () => ({
  default: {
    reLaunch: vi.fn(),
    setNavigationBarTitle: vi.fn(),
    showToast: vi.fn(),
    showLoading: vi.fn(),
    hideLoading: vi.fn(),
    setClipboardData: vi.fn(),
    showShareMenu: vi.fn(),
  },
  useDidShow: (callback: () => void) => {
    didShowCallbackRef.current = callback
  },
}))

vi.mock('@/shared/auth/auth-hooks', () => ({
  useRequireAuth: () => ({
    id: USER_ID,
    nickname: '微信用户',
    status: 'active',
    createdAt: '2026-11-07T10:00:00.000Z',
  }),
}))

vi.mock('@/pages/chat/hooks/useChatController', () => ({
  useChatController: () => controllerMock,
}))

vi.mock('@/pages/chat/hooks/useChatDetailModel', () => ({
  useChatDetailModel: () => detailModel,
}))

vi.mock('@/pages/chat/services/entry-form.service', () => ({
  entryFormService: { getEntryForm: getEntryFormMock },
}))

vi.mock('@/shared/skills/skill-catalog.service', () => ({
  fetchSkillCatalog: vi.fn(() =>
    Promise.resolve([
      {
        id: 'literature',
        shortLabel: '文献',
        name: '文献解答',
        description: '基于医学文献库的临床问答，给出有出处、有证据等级的循证解答。',
        placeholder: '提出临床问题，说说学科与想了解的深度',
        suggestions: ['高血压一线用药怎么选'],
        guide: {
          title: '文献解答助手',
          description: '基于医学文献库的临床问答',
          steps: [
            { title: '选择文献范围', description: '在下方表单中选择语言、学科与文献范围' },
            { title: '补充临床问题', description: '在输入框描述你的问题' },
            { title: '获取循证解答', description: '提交后生成带出处的回答' },
          ],
          ctaLabel: '开始问答',
        },
        paramsSchema: {
          type: 'object',
          properties: {
            lang: { type: 'string' },
            discipline: { type: 'string' },
            document: { type: 'string' },
            depth: { type: 'string' },
          },
        },
        subSkills: [
          {
            id: 'translate-clinical',
            name: '临床医学',
            description: '临床指南、共识、教材与论文支撑的临床医学文献问答。',
            placeholder: '描述你的临床问题，说说学科与想了解的深度',
            suggestions: ['这个病的发病机制和诊疗要点'],
          },
        ],
      },
    ]),
  ),
}))

describe('useChatDetailPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    getEntryFormMock.mockReset()
    getEntryFormMock.mockResolvedValue(undefined)
    useSkillCatalogStore.setState({ status: 'idle', skills: [] })
    for (const key of Object.keys(routerParams)) {
      routerParams[key] = undefined
    }
    detailModel.conversationId = 'conv-1'
    controllerMock.sendText.mockImplementation((conversationId: string | null) =>
      Promise.resolve({
        accepted: true,
        conversationId: conversationId ?? 'conv-created',
      }),
    )
  })

  it('history entry opens the routed conversation and sends with its id', async () => {
    routerParams.entry = 'history'
    routerParams.conversationId = 'conv-1'
    routerParams.prompt = '你好'

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(controllerMock.openConversation).toHaveBeenCalledWith('conv-1')
    })
    expect(result.current.model.sessionKey).toBe('history:conv-1')
    expect(result.current.model.draftSeed).toEqual({ text: '你好', seq: 1 })
    expect(controllerMock.startNewConversation).not.toHaveBeenCalled()

    await act(async () => {
      await result.current.actions.sendText('继续')
    })
    expect(controllerMock.sendText).toHaveBeenCalledWith('conv-1', '继续', null, {
      subSkillId: null,
    })
  })

  it('new entry resets scope and lazily adopts the created conversation', async () => {
    routerParams.entry = 'new'

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(controllerMock.startNewConversation).toHaveBeenCalled()
    })
    expect(result.current.model.sessionKey).toBe('new')
    expect(controllerMock.openConversation).not.toHaveBeenCalled()

    await act(async () => {
      await result.current.actions.sendText('第一条')
    })
    expect(controllerMock.sendText).toHaveBeenNthCalledWith(1, null, '第一条', null, {
      subSkillId: null,
    })

    await act(async () => {
      await result.current.actions.sendText('第二条')
    })
    expect(controllerMock.sendText).toHaveBeenNthCalledWith(2, 'conv-created', '第二条', null, {
      subSkillId: null,
    })
  })

  it('new entry with skill resets scope and presets skillId lazily', async () => {
    routerParams.entry = 'new'
    routerParams.skill = 'literature'

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(controllerMock.startNewConversation).toHaveBeenCalled()
    })
    expect(controllerMock.openConversation).not.toHaveBeenCalled()
    expect(result.current.model.sessionKey).toBe('new:skill:literature')
    await waitFor(() => {
      expect(result.current.model.composerPlaceholder).toBe('提出临床问题，说说学科与想了解的深度')
    })

    await act(async () => {
      await result.current.actions.sendText('高血压一线用药')
    })
    expect(controllerMock.sendText).toHaveBeenCalledWith(null, '高血压一线用药', 'literature', {
      subSkillId: null,
    })
  })

  it('new entry with sub skill extends session key and keeps level-1 skillId', async () => {
    routerParams.entry = 'new'
    routerParams.skill = 'literature'
    routerParams.sub = 'translate-clinical'

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(controllerMock.startNewConversation).toHaveBeenCalled()
    })
    expect(result.current.model.sessionKey).toBe('new:skill:literature:translate-clinical')

    await act(async () => {
      await result.current.actions.sendText('这个病的诊疗要点')
    })
    expect(controllerMock.sendText).toHaveBeenCalledWith(null, '这个病的诊疗要点', 'literature', {
      subSkillId: 'translate-clinical',
    })
  })

  it('skill entry marks isSkillEntry and shows pending thinking while awaiting reply', async () => {
    routerParams.entry = 'new'
    routerParams.skill = 'literature'

    let resolveSend: ((value: { accepted: boolean; conversationId: string }) => void) | undefined
    controllerMock.sendText.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveSend = resolve
        }),
    )

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(controllerMock.startNewConversation).toHaveBeenCalled()
    })
    expect(result.current.model.isSkillEntry).toBe(true)

    let sendPromise: Promise<boolean> | undefined
    act(() => {
      sendPromise = result.current.actions.sendText('高血压一线用药')
    })

    await waitFor(() => {
      expect(result.current.model.chatMessages.some((message) => message.isThinking === true)).toBe(
        true,
      )
    })

    await act(async () => {
      resolveSend?.({ accepted: true, conversationId: 'conv-created' })
      await sendPromise
    })
  })

  it('skill entry loads the entry form and submits params without sending', async () => {
    routerParams.entry = 'new'
    routerParams.skill = 'literature'
    getEntryFormMock.mockResolvedValue({
      title: '选择问答范围',
      submitLabel: '开始解答',
      fields: [
        {
          key: 'scope',
          label: '语言 / 学科 / 文献',
          type: 'cascade',
          required: true,
          levels: [
            { key: 'lang', label: '语言', options: ['中文', '日本語'] },
            { key: 'discipline', label: '学科' },
            { key: 'document', label: '文献' },
          ],
        },
        { key: 'depth', label: '深度', type: 'select', required: true },
      ],
    })

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(getEntryFormMock).toHaveBeenCalledWith('literature', undefined)
      expect(result.current.model.entryForm?.title).toBe('选择问答范围')
    })
    expect(result.current.model.isEntryFormLoading).toBe(false)

    act(() => {
      result.current.actions.handleEntryFormSubmit({
        scope: '["中文","内科学","内科学教材"]',
        depth: '详细展开',
      })
    })

    // 入口表单提交不发送消息；参数随首条消息 params 通道下发
    expect(controllerMock.sendText).not.toHaveBeenCalled()

    await act(async () => {
      await result.current.actions.sendText('高血压一线用药')
    })
    expect(controllerMock.sendText).toHaveBeenCalledWith(null, '高血压一线用药', 'literature', {
      subSkillId: null,
      params: { lang: '中文', discipline: '内科学', document: '内科学教材', depth: '详细展开' },
    })
  })

  it('skill entry exposes the guide and focuses composer on guide start without entry form', async () => {
    routerParams.entry = 'new'
    routerParams.skill = 'literature'

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(result.current.model.entryGuide?.title).toBe('文献解答助手')
    })
    expect(result.current.model.entryGuide?.steps).toHaveLength(3)

    act(() => {
      result.current.actions.handleGuideStart()
    })

    expect(result.current.model.composerFocusSeed).toEqual({ seq: 1 })
    expect(result.current.model.entryScrollIntoView).toBeUndefined()
  })

  it('guide start scrolls to the entry form anchor when a form exists', async () => {
    routerParams.entry = 'new'
    routerParams.skill = 'literature'
    getEntryFormMock.mockResolvedValue({
      title: '选择问答范围',
      fields: [{ key: 'depth', label: '深度', type: 'select', required: true }],
    })

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(result.current.model.entryForm?.title).toBe('选择问答范围')
    })

    act(() => {
      result.current.actions.handleGuideStart()
    })

    expect(result.current.model.entryScrollIntoView).toBe('chat-entry-form-1')
    expect(result.current.model.composerFocusSeed).toBeUndefined()
  })

  it('non-skill new entry is not a skill entry', async () => {
    routerParams.entry = 'new'

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(controllerMock.startNewConversation).toHaveBeenCalled()
    })
    expect(result.current.model.isSkillEntry).toBe(false)
  })

  it('reloadMessages and lifecycle commands use the scoped conversation', async () => {
    routerParams.entry = 'history'
    routerParams.conversationId = 'conv-1'

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(controllerMock.openConversation).toHaveBeenCalled()
    })

    act(() => {
      result.current.actions.reloadMessages()
    })
    expect(controllerMock.loadMessages).toHaveBeenCalledWith('conv-1')

    act(() => {
      result.current.actions.retryGeneration()
    })
    expect(controllerMock.retryGeneration).toHaveBeenCalledWith('conv-1')

    act(() => {
      result.current.actions.stopGeneration()
    })
    expect(controllerMock.stopGeneration).toHaveBeenCalledWith('conv-1')
  })
})
