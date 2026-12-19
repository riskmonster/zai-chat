import { create } from 'zustand'
import { createJSONStorage, persist } from 'zustand/middleware'

import type { AuthSession, AuthUser } from './auth-types'
import { authStorage } from './auth-storage'

interface AuthState {
  session: AuthSession | null
  /** access token 签发时刻（epoch ms）；用于到期前主动续期 */
  sessionIssuedAt: number | null
  setSession: (session: AuthSession) => void
  /** 凭据轮换后整体替换会话（如 refresh 签发新 token），重置签发时间 */
  replaceSession: (session: AuthSession) => void
  /** 仅更新会话内用户资料，保留 token 与签发时间 */
  patchSessionUser: (user: AuthUser) => void
  clearSession: () => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      session: null,
      sessionIssuedAt: null,
      setSession: (session) => set({ session, sessionIssuedAt: Date.now() }),
      replaceSession: (session) => set({ session, sessionIssuedAt: Date.now() }),
      patchSessionUser: (user) =>
        set((state) => (state.session === null ? state : { session: { ...state.session, user } })),
      clearSession: () => set({ session: null, sessionIssuedAt: null }),
    }),
    {
      name: 'auth-session',
      storage: createJSONStorage(() => authStorage),
      // 旧版本持久化数据可能携带 avatarUrl: null，水合时归一化为可选字段缺省
      merge: (persisted, current) => {
        const merged = { ...current, ...(persisted as Partial<AuthState>) }
        merged.session = sanitizeAuthSession(merged.session)
        return merged
      },
    },
  ),
)

export function getAuthAccessToken(): string | null {
  return useAuthStore.getState().session?.accessToken ?? null
}

export function clearAuthSession(): void {
  useAuthStore.getState().clearSession()
}

/** 归一化会话内用户资料：丢弃非字符串或空的 avatarUrl（旧持久化数据可能为 null） */
export function sanitizeAuthSession(session: AuthSession | null): AuthSession | null {
  if (session === null) {
    return null
  }
  const avatarUrl = session.user.avatarUrl
  if (avatarUrl === undefined || (typeof avatarUrl === 'string' && avatarUrl.length > 0)) {
    return session
  }
  const user = { ...session.user }
  delete user.avatarUrl
  return { ...session, user }
}
