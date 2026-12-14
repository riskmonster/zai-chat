import {
  authLogoutUsingPost,
  authRefreshUsingPost,
  authWxLoginUsingPost,
} from '@/generated/openapi'

import type { AuthSession } from './auth-types'

export interface AuthApi {
  login(code: string, privacyVersion: string): Promise<AuthSession>
  refresh(refreshToken: string): Promise<AuthSession>
  logout(): Promise<void>
}

export const authApi: AuthApi = {
  async login(code, privacyVersion) {
    const session = await authWxLoginUsingPost({
      body: { code, privacyVersion },
    })
    return session
  },
  async refresh(refreshToken) {
    return authRefreshUsingPost({
      body: { refreshToken },
      options: { skipAuthRefresh: true },
    })
  },
  async logout() {
    await authLogoutUsingPost({})
  },
}
