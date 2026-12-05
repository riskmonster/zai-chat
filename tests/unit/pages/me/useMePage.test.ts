import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useMePage } from '@/pages/me/useMePage'

const { didShowCallbackRef, logoutMock, reLaunchMock, showModalMock, showToastMock, user } =
  vi.hoisted(() => ({
    didShowCallbackRef: { current: undefined as undefined | (() => void) },
    logoutMock: vi.fn(),
    reLaunchMock: vi.fn(),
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

vi.mock('@tarojs/taro', () => ({
  default: {
    reLaunch: reLaunchMock,
    showModal: showModalMock,
    showToast: showToastMock,
  },
  useDidShow: (callback: () => void) => {
    didShowCallbackRef.current = callback
  },
}))

vi.mock('@/features/auth/public', () => ({
  authController: {
    logout: logoutMock,
  },
  useAuthUser: () => user,
}))

describe('useMePage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    didShowCallbackRef.current = undefined
    logoutMock.mockResolvedValue(undefined)
    reLaunchMock.mockResolvedValue(undefined)
  })

  it('maps the authenticated user into the profile model', () => {
    const { result } = renderHook(() => useMePage())

    expect(result.current.model.displayName).toBe('微信用户')
    expect(result.current.model.avatarFallback).toBe('微')
    expect(result.current.model.isLogoutDialogOpen).toBe(false)
  })

  it('owns privacy, about and logout dialog interactions', async () => {
    const { result } = renderHook(() => useMePage())

    act(() => {
      result.current.actions.openPrivacy()
      result.current.actions.openAbout()
      result.current.actions.openLogoutDialog()
    })
    expect(showModalMock).toHaveBeenCalledTimes(2)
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
      expect(reLaunchMock).toHaveBeenCalledWith({
        url: '/pages/login/index',
      })
    })
  })
})
