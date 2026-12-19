import { renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useAppTabBar } from '@/shared/ui/app-tab-bar/hooks/useAppTabBar'

const { navigateMock } = vi.hoisted(() => ({
  navigateMock: vi.fn(),
}))

vi.mock('tarojs-router-next', () => ({
  NavigateType: { redirectTo: 'redirectTo' },
  Router: { navigate: navigateMock },
}))

describe('useAppTabBar', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('exposes items and the active key', () => {
    const { result } = renderHook(() => useAppTabBar('chat'))

    expect(result.current.activeKey).toBe('chat')
    expect(result.current.items).toHaveLength(3)
  })

  it('navigates to the target tab page with redirectTo', () => {
    const { result } = renderHook(() => useAppTabBar('chat'))

    result.current.onSelect('me')

    expect(navigateMock).toHaveBeenCalledWith({ url: '/pages/me/index' }, { type: 'redirectTo' })
  })

  it('ignores selecting the already active tab', () => {
    const { result } = renderHook(() => useAppTabBar('skills'))

    result.current.onSelect('skills')

    expect(navigateMock).not.toHaveBeenCalled()
  })
})
