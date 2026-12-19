import { describe, expect, it, vi } from 'vitest'

import { sanitizeAuthSession } from '@/shared/auth/auth-store'
import type { AuthSession } from '@/shared/auth/auth-types'

vi.mock('@tarojs/taro', () => ({
  default: {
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

describe('sanitizeAuthSession', () => {
  it('returns null session as-is', () => {
    expect(sanitizeAuthSession(null)).toBeNull()
  })

  it('keeps a session without avatarUrl untouched', () => {
    expect(sanitizeAuthSession(session)).toBe(session)
  })

  it('keeps a non-empty avatarUrl untouched', () => {
    const withAvatar: AuthSession = {
      ...session,
      user: { ...session.user, avatarUrl: 'data:image/jpeg;base64,abc' },
    }
    expect(sanitizeAuthSession(withAvatar)).toBe(withAvatar)
  })

  it('drops a null avatarUrl persisted by older app versions', () => {
    const poisoned = {
      ...session,
      user: { ...session.user, avatarUrl: null },
    } as unknown as AuthSession

    const sanitized = sanitizeAuthSession(poisoned)

    expect(sanitized?.user.avatarUrl).toBeUndefined()
    expect(sanitized?.user.nickname).toBe(session.user.nickname)
  })

  it('drops an empty-string avatarUrl', () => {
    const emptyAvatar: AuthSession = {
      ...session,
      user: { ...session.user, avatarUrl: '' },
    }

    expect(sanitizeAuthSession(emptyAvatar)?.user.avatarUrl).toBeUndefined()
  })
})
