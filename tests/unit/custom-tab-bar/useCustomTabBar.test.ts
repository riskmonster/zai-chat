import { act, renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useCustomTabBarStore } from '@/shared/ui/custom-tab-bar/custom-tab-bar.store'
import { useCustomTabBar } from '@/shared/ui/custom-tab-bar/useCustomTabBar'

const { getCurrentPagesMock, switchTabMock } = vi.hoisted(() => ({
  getCurrentPagesMock: vi.fn(() => [{ route: 'pages/chat/index' }]),
  switchTabMock: vi.fn(),
}))

vi.mock('@tarojs/taro', () => ({
  default: {
    getCurrentPages: getCurrentPagesMock,
    switchTab: switchTabMock,
  },
}))

vi.mock('taro-hooks', async () => {
  const { useEffect } = await import('react')
  return {
    useMount: (callback: () => void) => {
      useEffect(callback, [])
    },
    usePromise:
      (method: (options: Record<string, unknown>) => unknown) =>
      (options?: Record<string, unknown>) => {
        method({
          ...(options ?? {}),
          success: () => undefined,
          fail: () => undefined,
        })
        return Promise.resolve()
      },
  }
})

describe('useCustomTabBar', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    useCustomTabBarStore.setState({ selectedIndex: 0 })
  })

  it('syncs selected tab from current route on mount', () => {
    getCurrentPagesMock.mockReturnValueOnce([{ route: 'pages/me/index' }])

    const { result } = renderHook(() => useCustomTabBar())

    expect(result.current.selectedIndex).toBe(2)
  })

  it('owns selected state and tab navigation', () => {
    const { result } = renderHook(() => useCustomTabBar())

    expect(result.current.selectedIndex).toBe(0)
    act(() => {
      result.current.onSwitchTab(2)
    })

    expect(result.current.selectedIndex).toBe(2)
    expect(switchTabMock).toHaveBeenCalledWith(expect.objectContaining({ url: '/pages/me/index' }))
  })
})
