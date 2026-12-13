import { act, renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useChatListPage } from '@/pages/chat/hooks/useChatListPage'

const {
  controllerMock,
  didShowCallbackRef,
  model,
  pageScrollToMock,
  routerNavigateMock,
  routerToLoginMock,
} = vi.hoisted(() => ({
  controllerMock: {
    loadDefaultConversation: vi.fn(),
    loadMessages: vi.fn(),
    openConversation: vi.fn(),
  },
  didShowCallbackRef: { current: undefined as undefined | (() => void) },
  model: {
    conversations: [],
    conversationPhase: 'empty' as const,
    conversationError: null,
  },
  pageScrollToMock: vi.fn(),
  routerNavigateMock: vi.fn(),
  routerToLoginMock: vi.fn(),
}))

vi.mock('tarojs-router-next', () => ({
  NavigateType: {
    navigateTo: 'navigateTo',
    redirectTo: 'redirectTo',
    reLaunch: 'reLaunch',
    switchTab: 'switchTab',
  },
  Router: {
    navigate: routerNavigateMock,
    toLogin: routerToLoginMock,
    toChat: vi.fn(),
    getParams: vi.fn(() => ({})),
  },
}))

vi.mock('@tarojs/taro', () => ({
  default: {
    pageScrollTo: pageScrollToMock,
  },
  useDidShow: (callback: () => void) => {
    didShowCallbackRef.current = callback
  },
}))

vi.mock('@/shared/auth/auth-hooks', () => ({
  useRequireAuth: () => ({
    id: '11111111-1111-4111-8111-111111111111',
    nickname: '微信用户',
    status: 'active',
    createdAt: '2026-11-07T10:00:00.000Z',
  }),
}))

vi.mock('@/pages/chat/hooks/useChatController', () => ({
  useChatController: () => controllerMock,
}))

vi.mock('@/pages/chat/hooks/useConversationListModel', () => ({
  useConversationListModel: () => model,
}))

describe('useChatListPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    didShowCallbackRef.current = undefined
  })

  it('owns page show loading, navigation and retry interactions', () => {
    const { result } = renderHook(() => useChatListPage())

    act(() => didShowCallbackRef.current?.())
    expect(controllerMock.loadDefaultConversation).toHaveBeenCalledWith(
      '11111111-1111-4111-8111-111111111111',
    )

    act(() => {
      result.current.actions.startNewConversation('帮我整理计划')
    })
    expect(routerNavigateMock).toHaveBeenCalledWith(
      { url: '/package-chat/pages/chat/detail' },
      {
        params: {
          entry: 'new',
          prompt: '帮我整理计划',
        },
      },
    )

    act(() => {
      result.current.actions.openHistoryConversation('conversation-1')
    })
    expect(controllerMock.loadMessages).toHaveBeenCalledWith('conversation-1')
    expect(routerNavigateMock).toHaveBeenLastCalledWith(
      { url: '/package-chat/pages/chat/detail' },
      { params: { entry: 'history', conversationId: 'conversation-1' } },
    )

    act(() => {
      result.current.actions.reloadConversations()
    })
    expect(controllerMock.loadDefaultConversation).toHaveBeenCalledTimes(2)
  })
})
