import Taro from '@tarojs/taro'

import { toAppError } from '@/shared/lib/errors'
import { usersApi } from '@/shared/api/users'

import { authApi, type AuthApi } from './auth-api'
import type { AuthSession, AuthUser } from './auth-types'
import { useAuthStore } from './auth-store'

/** access token 剩余有效期低于该余量时提前续期，避免请求在边界上 401 */
const TOKEN_REFRESH_MARGIN_MS = 60_000

export interface AuthControllerDependencies {
  api?: AuthApi
  users?: typeof usersApi
  login?: () => Promise<string>
  store?: typeof useAuthStore
  now?: () => number
}

export interface AuthController {
  loginWithWechat: (privacyVersion: string) => Promise<AuthSession>
  logout: () => Promise<void>
  refreshUser: () => Promise<AuthUser | null>
  /** 请求前钩子：返回当前可用 access token，临期时单飞续期；无会话返回 null */
  ensureAccessToken: () => Promise<string | null>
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
  now = () => Date.now(),
}: AuthControllerDependencies = {}): AuthController {
  let refreshInFlight: Promise<string | null> | null = null

  const refreshAccessToken = async (): Promise<string | null> => {
    const session = store.getState().session
    if (session === null) {
      return null
    }
    try {
      const next = await api.refresh(session.refreshToken)
      store.getState().replaceSession(next)
      return next.accessToken
    } catch {
      // 续期失败说明 refresh token 也已失效，清会话交给守卫/401 流程
      store.getState().clearSession()
      return null
    }
  }

  const ensureAccessToken = async (): Promise<string | null> => {
    const state = store.getState()
    const session = state.session
    if (session === null) {
      return null
    }
    const issuedAt = state.sessionIssuedAt
    const expiresAt = issuedAt === null ? 0 : issuedAt + session.accessTokenExpiresIn * 1000
    if (expiresAt - now() > TOKEN_REFRESH_MARGIN_MS) {
      return session.accessToken
    }
    // 单飞：并发请求共享同一次续期，避免 refresh token 轮换竞争
    refreshInFlight ??= refreshAccessToken().finally(() => {
      refreshInFlight = null
    })
    return refreshInFlight
  }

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
      store.getState().patchSessionUser(user)
      return user
    },

    ensureAccessToken,

    getSession() {
      return store.getState().session
    },

    getUser() {
      return store.getState().session?.user ?? null
    },
  }
}

export const authController = createAuthController()
