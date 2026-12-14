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
    },
  ),
)

export function getAuthAccessToken(): string | null {
  return useAuthStore.getState().session?.accessToken ?? null
}

export function clearAuthSession(): void {
  useAuthStore.getState().clearSession()
}
