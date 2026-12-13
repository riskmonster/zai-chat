import Taro from '@tarojs/taro'

import { toAppError } from '@/shared/lib/errors'
import { usersApi } from '@/shared/api/users'

import { authApi, type AuthApi } from './auth-api'
import type { AuthSession, AuthUser } from './auth-types'
import { useAuthStore } from './auth-store'

export interface AuthControllerDependencies {
  api?: AuthApi
  users?: typeof usersApi
  login?: () => Promise<string>
  store?: typeof useAuthStore
}

export interface AuthController {
  loginWithWechat: (privacyVersion: string) => Promise<AuthSession>
  logout: () => Promise<void>
  refreshUser: () => Promise<AuthUser | null>
  getSession: () => AuthSession | null
  getUser: () => AuthUser | null
}

async function requestWechatCode(): Promise<string> {
  const result = await Taro.login()
  if (!result.code) {
    throw new Error('未获取到微信登录凭证')
  }
  return result.code
}

function toAuthUser(profile: {
  id: string
  nickname: string
  avatarUrl?: string
  status: 'active' | 'disabled'
  createdAt: string
}): AuthUser {
  return {
    id: profile.id,
    nickname: profile.nickname,
    ...(profile.avatarUrl !== undefined ? { avatarUrl: profile.avatarUrl } : {}),
    status: profile.status,
    createdAt: profile.createdAt,
  }
}

export function createAuthController({
  api = authApi,
  users = usersApi,
  login = requestWechatCode,
  store = useAuthStore,
}: AuthControllerDependencies = {}): AuthController {
  return {
    async loginWithWechat(privacyVersion) {
      const version = privacyVersion.trim()
      if (version.length === 0) {
        throw toAppError('请先同意隐私政策', 'REQUEST_FAILED')
      }
      try {
        const code = await login()
        const session = await api.login(code, version)
        store.getState().setSession(session)
        return session
      } catch (error) {
        throw toAppError(error, 'NETWORK_ERROR')
      }
    },

    async logout() {
      try {
        if (store.getState().session !== null) {
          await api.logout()
        }
      } finally {
        store.getState().clearSession()
      }
    },

    async refreshUser() {
      const session = store.getState().session
      if (session === null) {
        return null
      }
      const profile = await users.getMe()
      const user = toAuthUser(profile)
      store.getState().setSession({ ...session, user })
      return user
    },

    getSession() {
      return store.getState().session
    },

    getUser() {
      return store.getState().session?.user ?? null
    },
  }
}

export const authController = createAuthController()
