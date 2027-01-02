import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useMePage } from '@/pages/me/hooks/useMePage'

const {
  didShowCallbackRef,
  logoutMock,
  readFileMock,
  refreshUserMock,
  routerNavigateMock,
  routerToLoginMock,
  setClipboardDataMock,
  showModalMock,
  showToastMock,
  updateProfileMock,
  user,
} = vi.hoisted(() => ({
  didShowCallbackRef: { current: undefined as undefined | (() => void) },
  logoutMock: vi.fn(),
  readFileMock: vi.fn(),
  refreshUserMock: vi.fn(),
  routerNavigateMock: vi.fn(),
  routerToLoginMock: vi.fn(),
  setClipboardDataMock: vi.fn(),
  showModalMock: vi.fn(),
  showToastMock: vi.fn(),
  updateProfileMock: vi.fn(),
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
    getFileSystemManager: () => ({
      readFile: readFileMock,
    }),
  },
  useDidShow: (callback: () => void) => {
    didShowCallbackRef.current = callback
  },
}))

vi.mock('@/shared/api/users', () => ({
  usersApi: {
    updateProfile: updateProfileMock,
  },
}))

vi.mock('@/shared/auth/auth-controller', () => ({
  authController: {
    logout: logoutMock,
    refreshUser: refreshUserMock,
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
    refreshUserMock.mockResolvedValue(null)
    setClipboardDataMock.mockResolvedValue({})
    showToastMock.mockResolvedValue({})
    updateProfileMock.mockResolvedValue({})
    readFileMock.mockImplementation((options: { success?: (result: { data: string }) => void }) => {
      options.success?.({ data: 'aGVsbG8=' })
    })
  })

  it('maps the authenticated user into the profile model', () => {
    const { result } = renderHook(() => useMePage())

    expect(result.current.model.displayName).toBe('微信用户')
    expect(result.current.model.avatarFallback).toBe('微')
    expect(result.current.model.isLogoutDialogOpen).toBe(false)
    expect(result.current.model.idLabel).toBe('ID: 11111111')
    expect(result.current.model.metaLabel).toMatch(/^注册于 \d{4}-\d{2}-\d{2}$/)
    expect(result.current.model.groups).toHaveLength(1)
    const items = result.current.model.groups[0]?.items ?? []
    expect(items).toHaveLength(3)
    expect(items[0]?.id).toBe('clearHistory')
    expect(items[0]?.action).toBe('clearHistory')
    expect(items[0]?.url).toBeUndefined()
    expect(items[1]?.url).toBe('/package-mine/pages/me/privacy/index')
    expect(items[2]?.url).toBe('/package-mine/pages/me/about/index')
  })

  it('copies the derived user id', async () => {
    const { result } = renderHook(() => useMePage())

    act(() => {
      result.current.actions.copyUserId()
    })

    await waitFor(() => {
      expect(setClipboardDataMock).toHaveBeenCalledWith({
        data: '11111111-1111-4111-8111-111111111111',
      })
    })
    await waitFor(() => {
      expect(showToastMock).toHaveBeenCalledWith({ title: 'ID 已复制', icon: 'none' })
    })
  })

  it('opens the profile editor with the current user draft', () => {
    const { result } = renderHook(() => useMePage())

    act(() => {
      result.current.actions.openProfileEdit()
    })

    expect(result.current.model.isProfileEditOpen).toBe(true)
    expect(result.current.model.profileDraftNickname).toBe('微信用户')
    expect(result.current.model.profileDraftAvatarUrl).toBe('')
  })

  it('rejects saving a blank nickname without calling the API', async () => {
    const { result } = renderHook(() => useMePage())

    act(() => {
      result.current.actions.openProfileEdit()
    })
    act(() => {
      result.current.actions.changeProfileNickname('   ')
    })
    act(() => {
      result.current.actions.saveProfile()
    })

    await waitFor(() => {
      expect(result.current.model.profileEditError).toBe('请输入昵称')
    })
    expect(updateProfileMock).not.toHaveBeenCalled()
  })

  it('saves nickname and chosen avatar then refreshes the session user', async () => {
    const { result } = renderHook(() => useMePage())

    act(() => {
      result.current.actions.openProfileEdit()
    })
    act(() => {
      result.current.actions.chooseProfileAvatar('wxfile://tmp/avatar.jpg')
    })
    await waitFor(() => {
      expect(result.current.model.profileDraftAvatarUrl).toBe('data:image/jpeg;base64,aGVsbG8=')
    })
    act(() => {
      result.current.actions.changeProfileNickname('  阿翟  ')
    })
    await waitFor(() => {
      expect(result.current.model.profileDraftNickname).toBe('  阿翟  ')
    })
    act(() => {
      result.current.actions.saveProfile()
    })

    await waitFor(() => {
      expect(updateProfileMock).toHaveBeenCalledWith({
        nickname: '阿翟',
        avatarData: 'data:image/jpeg;base64,aGVsbG8=',
      })
    })
    await waitFor(() => {
      expect(refreshUserMock).toHaveBeenCalledOnce()
    })
    await waitFor(() => {
      expect(result.current.model.isProfileEditOpen).toBe(false)
    })
    expect(showToastMock).toHaveBeenCalledWith({ title: '资料已保存', icon: 'none' })
  })

  it('surfaces a save failure and keeps the editor open', async () => {
    updateProfileMock.mockRejectedValue(new Error('boom'))
    const { result } = renderHook(() => useMePage())

    act(() => {
      result.current.actions.openProfileEdit()
    })
    act(() => {
      result.current.actions.saveProfile()
    })

    await waitFor(() => {
      expect(result.current.model.profileEditError).not.toBe('')
    })
    expect(result.current.model.isProfileEditOpen).toBe(true)
    expect(result.current.model.isSavingProfile).toBe(false)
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
