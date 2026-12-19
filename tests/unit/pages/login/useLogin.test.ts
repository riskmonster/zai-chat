import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useLogin } from '@/pages/login/hooks/useLogin'
import { LOGIN_PAGE_COPY, PRIVACY_VERSION } from '@/pages/login/models/login-page.model'

const { didShowCallbackRef, getSessionMock, loginWithWechatMock, redirectToMock, showModalMock } =
  vi.hoisted(() => ({
    didShowCallbackRef: { current: undefined as undefined | (() => void) },
    getSessionMock: vi.fn(),
    loginWithWechatMock: vi.fn(),
    redirectToMock: vi.fn(),
    showModalMock: vi.fn(),
  }))

vi.mock('@tarojs/taro', () => ({
  default: {
    showModal: showModalMock,
    redirectTo: redirectToMock,
  },
  useDidShow: (callback: () => void) => {
    didShowCallbackRef.current = callback
  },
}))

vi.mock('@/shared/auth/auth-controller', () => ({
  authController: {
    getSession: getSessionMock,
    loginWithWechat: loginWithWechatMock,
  },
}))

describe('useLogin', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    didShowCallbackRef.current = undefined
    getSessionMock.mockReturnValue(null)
    loginWithWechatMock.mockResolvedValue(undefined)
    redirectToMock.mockResolvedValue({})
  })

  it('redirects to chat on didShow when a session already exists', () => {
    getSessionMock.mockReturnValue({ accessToken: 'token' })
    renderHook(() => useLogin())

    expect(didShowCallbackRef.current).toBeTypeOf('function')
    act(() => {
      didShowCallbackRef.current?.()
    })
    expect(redirectToMock).toHaveBeenCalledWith({ url: '/pages/chat/index' })
  })

  it('does not redirect when there is no session', () => {
    renderHook(() => useLogin())

    act(() => {
      didShowCallbackRef.current?.()
    })
    expect(redirectToMock).not.toHaveBeenCalled()
  })

  it('rejects login without privacy acceptance and surfaces the copy', async () => {
    const { result } = renderHook(() => useLogin())

    act(() => {
      result.current.actions.login()
    })

    await waitFor(() => {
      expect(result.current.model.errorMessage).toBe(LOGIN_PAGE_COPY.privacyRequired)
    })
    expect(loginWithWechatMock).not.toHaveBeenCalled()
    expect(result.current.model.isSubmitting).toBe(false)
  })

  it('toggles privacy acceptance and clears the error', async () => {
    const { result } = renderHook(() => useLogin())

    act(() => {
      result.current.actions.login()
    })
    await waitFor(() => {
      expect(result.current.model.errorMessage).toBe(LOGIN_PAGE_COPY.privacyRequired)
    })

    act(() => {
      result.current.actions.togglePrivacy(true)
    })
    expect(result.current.model.hasAcceptedPrivacy).toBe(true)
    expect(result.current.model.errorMessage).toBe('')
  })

  it('toggles the agreement switch and clears the error when accepted', async () => {
    const { result } = renderHook(() => useLogin())

    act(() => {
      result.current.actions.login()
    })
    await waitFor(() => {
      expect(result.current.model.errorMessage).not.toBe('')
    })

    act(() => {
      result.current.actions.togglePrivacyAgreement()
    })
    expect(result.current.model.hasAcceptedPrivacy).toBe(true)
    expect(result.current.model.errorMessage).toBe('')

    act(() => {
      result.current.actions.togglePrivacyAgreement()
    })
    expect(result.current.model.hasAcceptedPrivacy).toBe(false)
  })

  it('logs in with the privacy version and switches to chat on success', async () => {
    const { result } = renderHook(() => useLogin())

    act(() => {
      result.current.actions.togglePrivacy(true)
    })
    await waitFor(() => {
      expect(result.current.model.hasAcceptedPrivacy).toBe(true)
    })
    act(() => {
      result.current.actions.login()
    })

    await waitFor(() => {
      expect(loginWithWechatMock).toHaveBeenCalledWith(PRIVACY_VERSION)
    })
    await waitFor(() => {
      expect(redirectToMock).toHaveBeenCalledWith({ url: '/pages/chat/index' })
    })
    expect(result.current.model.isSubmitting).toBe(false)
    expect(result.current.model.errorMessage).toBe('')
  })

  it('maps login failure to an error message and resets submitting', async () => {
    loginWithWechatMock.mockRejectedValue(new Error('network down'))
    const { result } = renderHook(() => useLogin())

    act(() => {
      result.current.actions.togglePrivacy(true)
    })
    await waitFor(() => {
      expect(result.current.model.hasAcceptedPrivacy).toBe(true)
    })
    act(() => {
      result.current.actions.login()
    })

    await waitFor(() => {
      expect(result.current.model.errorMessage).not.toBe('')
    })
    expect(result.current.model.isSubmitting).toBe(false)
    expect(redirectToMock).not.toHaveBeenCalled()
  })

  it('opens the privacy modal via showModal', () => {
    const { result } = renderHook(() => useLogin())

    act(() => {
      result.current.actions.openPrivacy()
    })

    expect(showModalMock).toHaveBeenCalledWith(
      expect.objectContaining({ showCancel: false, confirmText: '知道了' }),
    )
  })
})
