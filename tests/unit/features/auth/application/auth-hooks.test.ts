import { act, renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useRequireAuth } from '@/features/auth/application/auth-hooks'

const { didShowCallbackRef, sessionRef, toLoginMock } = vi.hoisted(() => ({
  didShowCallbackRef: { current: undefined as undefined | (() => void) },
  sessionRef: { current: null as null | Record<string, unknown> },
  toLoginMock: vi.fn(),
}))

vi.mock('tarojs-router-next', () => ({
  NavigateType: { reLaunch: 'reLaunch' },
  Router: { toLogin: toLoginMock },
}))

vi.mock('@tarojs/taro', () => ({
  useDidShow: (callback: () => void) => {
    didShowCallbackRef.current = callback
  },
}))

vi.mock('@/features/auth/store/auth-store', () => ({
  useAuthStore: (selector: (state: { session: { user: unknown } | null }) => unknown) =>
    selector({ session: sessionRef.current === null ? null : { user: sessionRef.current } }),
}))

describe('useRequireAuth', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    didShowCallbackRef.current = undefined
    sessionRef.current = null
  })

  it('redirects to login on page show when session is missing', () => {
    const { result } = renderHook(() => useRequireAuth())

    expect(result.current).toBeNull()
    act(() => {
      didShowCallbackRef.current?.()
    })
    expect(toLoginMock).toHaveBeenCalledWith({ type: 'reLaunch' })
  })

  it('returns the user and does not redirect when session exists', () => {
    sessionRef.current = { id: 'user-1' }

    const { result } = renderHook(() => useRequireAuth())

    expect(result.current).toEqual({ id: 'user-1' })
    act(() => {
      didShowCallbackRef.current?.()
    })
    expect(toLoginMock).not.toHaveBeenCalled()
  })
})
