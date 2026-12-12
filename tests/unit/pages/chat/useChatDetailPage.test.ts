import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useChatDetailPage } from '@/pages/chat/hooks/useChatDetailPage'

const USER_ID = '11111111-1111-4111-8111-111111111111'

const { controllerMock, detailModel, routerParams, didShowCallbackRef } = vi.hoisted(() => {
  const detailModel: {
    conversationId: string | null
    messages: unknown[]
    runPhase: 'idle'
    runError: null
    messageError: null
    messagePhase: 'empty'
    canRetry: boolean
  } = {
    conversationId: 'conv-1',
    messages: [],
    runPhase: 'idle',
    runError: null,
    messageError: null,
    messagePhase: 'empty',
    canRetry: false,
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
    chooseMessageFile: vi.fn(),
    chooseMedia: vi.fn(),
    getFileSystemManager: vi.fn(() => ({ readFile: vi.fn() })),
    setClipboardData: vi.fn(),
    showShareMenu: vi.fn(),
  },
  useDidShow: (callback: () => void) => {
    didShowCallbackRef.current = callback
  },
}))

vi.mock('@/features/auth/public', () => ({
  useRequireAuth: () => ({
    id: USER_ID,
    nickname: '微信用户',
    status: 'active',
    createdAt: '2026-11-07T10:00:00.000Z',
  }),
}))

vi.mock('@/features/chat/public', () => {
  const chatPublicMock: Record<string, unknown> = {
    chatController: controllerMock,
    useChatDetailModel: () => detailModel,
  }
  Object.defineProperty(chatPublicMock, 'CHAT_SKILLS', {
    enumerable: true,
    value: [
      {
        id: 'wear',
        shortLabel: '衣',
        name: '穿搭',
        placeholder: '描述场合、天气，或上传想搭配的单品',
        suggestions: ['今天通勤怎么穿'],
      },
    ],
  })
  return chatPublicMock
})

describe('useChatDetailPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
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
    expect(result.current.model.initialPrompt).toBe('你好')
    expect(controllerMock.startNewConversation).not.toHaveBeenCalled()

    await act(async () => {
      await result.current.actions.sendText('继续')
    })
    expect(controllerMock.sendText).toHaveBeenCalledWith('conv-1', '继续', null)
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
    expect(controllerMock.sendText).toHaveBeenNthCalledWith(1, null, '第一条', null)

    await act(async () => {
      await result.current.actions.sendText('第二条')
    })
    expect(controllerMock.sendText).toHaveBeenNthCalledWith(2, 'conv-created', '第二条', null)
  })

  it('new entry with skill resets scope and presets skillId lazily', async () => {
    routerParams.entry = 'new'
    routerParams.skill = 'wear'

    const { result } = renderHook(() => useChatDetailPage())

    act(() => {
      didShowCallbackRef.current?.()
    })

    await waitFor(() => {
      expect(controllerMock.startNewConversation).toHaveBeenCalled()
    })
    expect(controllerMock.openConversation).not.toHaveBeenCalled()
    expect(result.current.model.sessionKey).toBe('new:skill:wear')
    expect(result.current.model.composerPlaceholder).toBe('描述场合、天气，或上传想搭配的单品')

    await act(async () => {
      await result.current.actions.sendText('通勤穿搭')
    })
    expect(controllerMock.sendText).toHaveBeenCalledWith(null, '通勤穿搭', 'wear')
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
