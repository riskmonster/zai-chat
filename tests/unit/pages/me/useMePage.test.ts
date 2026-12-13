import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useMePage } from '@/pages/me/hooks/useMePage'
import { MeMenuItemId } from '@/pages/me/models/me-page.model'

const {
  didShowCallbackRef,
  logoutMock,
  routerNavigateMock,
  routerToLoginMock,
  setClipboardDataMock,
  showModalMock,
  showToastMock,
  user,
} = vi.hoisted(() => ({
  didShowCallbackRef: { current: undefined as undefined | (() => void) },
  logoutMock: vi.fn(),
  routerNavigateMock: vi.fn(),
  routerToLoginMock: vi.fn(),
  setClipboardDataMock: vi.fn(),
  showModalMock: vi.fn(),
  showToastMock: vi.fn(),
  user: {
    id: '11111111-1111-4111-8111-111111111111',
    nickname: '微信用户',
    avatarUrl: undefined,
    status: 'active' as const,
    createdAt: '2026-11-07T10:00:00.000Z',
  },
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
    showModal: showModalMock,
    showToast: showToastMock,
    setClipboardData: setClipboardDataMock,
  },
  useDidShow: (callback: () => void) => {
    didShowCallbackRef.current = callback
  },
}))

vi.mock('@/shared/auth/auth-controller', () => ({
  authController: {
    logout: logoutMock,
  },
}))

vi.mock('@/shared/auth/auth-hooks', () => ({
  useRequireAuth: () => user,
}))

describe('useMePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    didShowCallbackRef.current = undefined
    logoutMock.mockResolvedValue(undefined)
    setClipboardDataMock.mockResolvedValue({})
  })

  it('maps the authenticated user into the profile model', () => {
    const { result } = renderHook(() => useMePage())

    expect(result.current.model.displayName).toBe('微信用户')
    expect(result.current.model.avatarFallback).toBe('微')
    expect(result.current.model.isLogoutDialogOpen).toBe(false)
    expect(result.current.model.idLabel).toBe('ID: 11111111')
    expect(result.current.model.groups).toHaveLength(1)
    const items = result.current.model.groups[0]?.items ?? []
    expect(items).toHaveLength(2)
    const modelSettings = items.find((item) => item.id === MeMenuItemId.MODEL_SETTINGS)
    const about = items.find((item) => item.id === MeMenuItemId.ABOUT)
    expect(modelSettings?.url).toBe('/package-mine/pages/me/about/model-settings/index')
    expect(about?.url).toBe('/package-mine/pages/me/about/index')
  })

  it('copies the derived user id and toasts reserved entries', async () => {
    const { result } = renderHook(() => useMePage())

    act(() => {
      result.current.actions.copyUserId()
      result.current.actions.openProfileSoon()
      result.current.actions.openQrSoon()
    })

    await waitFor(() => {
      expect(setClipboardDataMock).toHaveBeenCalledWith({
        data: '11111111-1111-4111-8111-111111111111',
      })
    })
    await waitFor(() => {
      expect(showToastMock).toHaveBeenCalledWith({ title: 'ID 已复制', icon: 'none' })
    })
    expect(showToastMock).toHaveBeenCalledWith({
      title: '个人信息页即将上线',
      icon: 'none',
    })
    expect(showToastMock).toHaveBeenCalledWith({
      title: '我的二维码即将上线',
      icon: 'none',
    })
  })

  it('owns the logout dialog interaction', async () => {
    const { result } = renderHook(() => useMePage())

    act(() => {
      result.current.actions.openLogoutDialog()
    })
    expect(result.current.model.isLogoutDialogOpen).toBe(true)

    act(() => {
      result.current.actions.closeLogoutDialog()
      result.current.actions.openLogoutDialog()
      result.current.actions.confirmLogout()
    })

    await waitFor(() => {
      expect(logoutMock).toHaveBeenCalledOnce()
    })
    await waitFor(() => {
      expect(routerToLoginMock).toHaveBeenCalledWith({ type: 'reLaunch' })
    })
  })
})
