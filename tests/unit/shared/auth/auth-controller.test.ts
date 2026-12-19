import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { AuthApi } from '@/shared/auth/auth-api'
import { createAuthController } from '@/shared/auth/auth-controller'
import type { AuthSession } from '@/shared/auth/auth-types'
import { useAuthStore } from '@/shared/auth/auth-store'

vi.mock('@tarojs/taro', () => ({
  default: {
    login: vi.fn(),
    getStorageSync: vi.fn(() => ''),
    setStorageSync: vi.fn(),
    removeStorageSync: vi.fn(),
  },
}))

const session: AuthSession = {
  accessToken: 'access-token',
  accessTokenExpiresIn: 900,
  refreshToken: 'refresh-token',
  refreshTokenExpiresIn: 2_592_000,
  user: {
    id: '11111111-1111-4111-8111-111111111111',
    nickname: '微信用户',
    status: 'active',
    createdAt: '2026-11-08T10:00:00.000Z',
  },
}

const refreshedSession: AuthSession = {
  ...session,
  accessToken: 'access-token-2',
  refreshToken: 'refresh-token-2',
}

function createApi(overrides: Partial<AuthApi> = {}): AuthApi {
  return {
    login: vi.fn(),
    refresh: vi.fn(),
    logout: vi.fn(),
    ...overrides,
  }
}

describe('authController', () => {
  beforeEach(() => {
    useAuthStore.setState({ session: null, sessionIssuedAt: null })
  })

  it('exchanges a WeChat code and persists the application session', async () => {
    const loginRequest = vi.fn().mockResolvedValue(session)
    const api = createApi({ login: loginRequest })
    const controller = createAuthController({
      api,
      login: vi.fn().mockResolvedValue('wx-code'),
    })

    await expect(controller.loginWithWechat('2026-11')).resolves.toEqual(session)
    expect(loginRequest).toHaveBeenCalledWith('wx-code', '2026-11')
    expect(useAuthStore.getState().session).toEqual(session)
    expect(useAuthStore.getState().sessionIssuedAt).not.toBeNull()
  })

  it('clears local credentials after logout', async () => {
    useAuthStore.setState({ session })
    const logoutRequest = vi.fn().mockResolvedValue(undefined)
    const controller = createAuthController({ api: createApi({ logout: logoutRequest }) })

    await controller.logout()

    expect(logoutRequest).toHaveBeenCalledOnce()
    expect(useAuthStore.getState().session).toBeNull()
  })

  it('refreshes the session user from the profile endpoint', async () => {
    useAuthStore.setState({ session, sessionIssuedAt: 1_000 })
    const refreshedUser = {
      id: session.user.id,
      nickname: '新昵称',
      avatarUrl: 'https://example.com/avatar.png',
      status: 'active' as const,
      createdAt: session.user.createdAt,
    }
    const getMe = vi.fn().mockResolvedValue(refreshedUser)
    const controller = createAuthController({
      api: createApi(),
      users: { getMe },
    })

    await expect(controller.refreshUser()).resolves.toEqual(refreshedUser)
    expect(getMe).toHaveBeenCalledOnce()
    expect(useAuthStore.getState().session?.user).toEqual(refreshedUser)
    // refreshUser 不得重置 token 签发时间
    expect(useAuthStore.getState().sessionIssuedAt).toBe(1_000)
  })

  it('drops a null avatarUrl returned by the profile endpoint', async () => {
    useAuthStore.setState({ session })
    const getMe = vi.fn().mockResolvedValue({ ...session.user, avatarUrl: null })
    const controller = createAuthController({
      api: createApi(),
      users: { getMe },
    })

    const user = await controller.refreshUser()

    expect(user?.avatarUrl).toBeUndefined()
    expect(useAuthStore.getState().session?.user.avatarUrl).toBeUndefined()
  })

  it('returns null from refreshUser without a session', async () => {
    const getMe = vi.fn()
    const controller = createAuthController({
      api: createApi(),
      users: { getMe },
    })

    await expect(controller.refreshUser()).resolves.toBeNull()
    expect(getMe).not.toHaveBeenCalled()
  })

  it('returns the current token without refreshing when the session is fresh', async () => {
    const now = 1_000_000
    useAuthStore.setState({ session, sessionIssuedAt: now })
    const refreshRequest = vi.fn()
    const controller = createAuthController({
      api: createApi({ refresh: refreshRequest }),
      now: () => now,
    })

    await expect(controller.ensureAccessToken()).resolves.toBe('access-token')
    expect(refreshRequest).not.toHaveBeenCalled()
  })

  it('refreshes a near-expiry token once for concurrent callers', async () => {
    const issuedAt = 1_000_000
    const now = issuedAt + 900_000 - 30_000 // 距过期 30s，进入续期余量
    useAuthStore.setState({ session, sessionIssuedAt: issuedAt })
    const refreshRequest = vi.fn().mockResolvedValue(refreshedSession)
    const controller = createAuthController({
      api: createApi({ refresh: refreshRequest }),
      now: () => now,
    })

    const [first, second] = await Promise.all([
      controller.ensureAccessToken(),
      controller.ensureAccessToken(),
    ])

    expect(first).toBe('access-token-2')
    expect(second).toBe('access-token-2')
    expect(refreshRequest).toHaveBeenCalledTimes(1)
    expect(refreshRequest).toHaveBeenCalledWith('refresh-token')
    expect(useAuthStore.getState().session?.accessToken).toBe('access-token-2')
    expect(useAuthStore.getState().sessionIssuedAt).toBeGreaterThan(issuedAt)
  })

  it('clears the session when token refresh fails', async () => {
    useAuthStore.setState({ session, sessionIssuedAt: 0 })
    const controller = createAuthController({
      api: createApi({ refresh: vi.fn().mockRejectedValue(new Error('expired')) }),
      now: () => 2_000_000,
    })

    await expect(controller.ensureAccessToken()).resolves.toBeNull()
    expect(useAuthStore.getState().session).toBeNull()
  })

  it('returns null without a session', async () => {
    const controller = createAuthController({ api: createApi() })
    await expect(controller.ensureAccessToken()).resolves.toBeNull()
  })
})
