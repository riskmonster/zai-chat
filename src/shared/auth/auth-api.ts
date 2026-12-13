import { authLogoutUsingPost, authWxLoginUsingPost } from '@/generated/openapi'

import type { AuthSession } from './auth-types'

export interface AuthApi {
  login(code: string, privacyVersion: string): Promise<AuthSession>
  logout(): Promise<void>
}

export const authApi: AuthApi = {
  async login(code, privacyVersion) {
    const session = await authWxLoginUsingPost({
      body: { code, privacyVersion },
    })
    return session
  },
  async logout() {
    await authLogoutUsingPost({})
  },
}
