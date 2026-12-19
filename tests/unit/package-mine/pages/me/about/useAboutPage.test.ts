import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useAboutPage } from '@/package-mine/pages/me/about/hooks/useAboutPage'

const { fetchAboutInfoMock, navigateMock } = vi.hoisted(() => ({
  fetchAboutInfoMock: vi.fn(),
  navigateMock: vi.fn(),
}))

vi.mock('@/package-mine/pages/me/about/services/about.service', () => ({
  fetchAboutInfo: fetchAboutInfoMock,
}))

vi.mock('tarojs-router-next', () => ({
  Router: { navigate: navigateMock },
}))

vi.mock('@/shared/auth/auth-hooks', () => ({
  useRequireAuth: () => ({ id: 'user-1' }),
}))

describe('useAboutPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('loads about info from the service and maps it into the model', async () => {
    fetchAboutInfoMock.mockResolvedValue({
      name: '小翟',
      version: '1.0.0',
      description: '面向微信小程序的 AI 聊天助手',
      content: '第一行\n第二行',
    })
    const { result } = renderHook(() => useAboutPage())

    expect(result.current.model.status).toBe('loading')
    await waitFor(() => {
      expect(result.current.model.status).toBe('ready')
    })
    expect(result.current.model.title).toBe('小翟')
    expect(result.current.model.version).toBe('v1.0.0')
    expect(result.current.model.content).toBe('第一行\n第二行')
    expect(result.current.model.versionNote).toBe('Taro React 技术基线 · 4.3.2')
  })

  it('surfaces an error state and retries', async () => {
    fetchAboutInfoMock.mockRejectedValueOnce(new Error('network down'))
    const { result } = renderHook(() => useAboutPage())

    await waitFor(() => {
      expect(result.current.model.status).toBe('error')
    })
    expect(result.current.model.errorMessage).not.toBe('')

    fetchAboutInfoMock.mockResolvedValueOnce({
      name: '小翟',
      version: '1.0.0',
      description: '',
      content: 'ok',
    })
    act(() => {
      result.current.actions.retry()
    })
    await waitFor(() => {
      expect(result.current.model.status).toBe('ready')
    })
    expect(fetchAboutInfoMock).toHaveBeenCalledTimes(2)
  })

  it('navigates to the chat detail page with the about skill entry', async () => {
    fetchAboutInfoMock.mockResolvedValue({
      name: '小翟',
      version: '1.0.0',
      description: '',
      content: 'ok',
    })
    const { result } = renderHook(() => useAboutPage())
    await waitFor(() => {
      expect(result.current.model.status).toBe('ready')
    })

    act(() => {
      result.current.actions.openAssistantChat()
    })

    expect(navigateMock).toHaveBeenCalledWith(
      { url: '/package-chat/pages/chat/detail' },
      { params: { entry: 'new', skill: 'about' } },
    )
  })
})
