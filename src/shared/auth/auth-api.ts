import {
  authLogoutUsingPost,
  authRefreshUsingPost,
  authWxLoginUsingPost,
} from '@/generated/openapi'
import type { AuthSession as AuthSessionDto } from '@/generated/openapi'

import type { AuthSession, AuthUser } from './auth-types'

export interface AuthApi {
  login(code: string, privacyVersion: string): Promise<AuthSession>
  refresh(refreshToken: string): Promise<AuthSession>
  logout(): Promise<void>
}

export function toAuthUser(user: {
  id: string
  nickname: string
  avatarUrl?: string | null
  status: 'active' | 'disabled'
  createdAt: string
}): AuthUser {
  return {
    id: user.id,
    nickname: user.nickname,
    ...(typeof user.avatarUrl === 'string' && user.avatarUrl.length > 0
      ? { avatarUrl: user.avatarUrl }
      : {}),
    status: user.status,
    createdAt: user.createdAt,
  }
}

function toAuthSession(dto: AuthSessionDto): AuthSession {
  return {
    accessToken: dto.accessToken,
    accessTokenExpiresIn: dto.accessTokenExpiresIn,
    refreshToken: dto.refreshToken,
    refreshTokenExpiresIn: dto.refreshTokenExpiresIn,
    user: toAuthUser(dto.user),
  }
}

export const authApi: AuthApi = {
  async login(code, privacyVersion) {
    const session = await authWxLoginUsingPost({
      body: { code, privacyVersion },
    })
    return toAuthSession(session)
  },
  async refresh(refreshToken) {
    const session = await authRefreshUsingPost({
      body: { refreshToken },
      options: { skipAuthRefresh: true },
    })
    return toAuthSession(session)
  },
  async logout() {
    await authLogoutUsingPost({})
  },
}
