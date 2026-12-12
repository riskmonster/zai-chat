import { beforeEach, describe, expect, it, vi } from 'vitest'

import { registerAuthGuard } from '@/features/auth/application/auth-guard'
import type { RouteContext } from 'tarojs-router-next'

const { middlewareRef, sessionRef, toLoginMock, nextMock } = vi.hoisted(() => ({
  middlewareRef: {
    current: undefined as
      | undefined
      | {
          handler: (ctx: RouteContext, next: () => Promise<unknown>) => Promise<void>
          condition: ((ctx: RouteContext) => boolean) | undefined
        },
  },
  sessionRef: { current: null as null | Record<string, unknown> },
  toLoginMock: vi.fn(),
  nextMock: vi.fn(),
}))

vi.mock('tarojs-router-next', () => ({
  NavigateType: { reLaunch: 'reLaunch' },
  Router: { toLogin: toLoginMock },
  registerMiddleware: (
    handler: (ctx: RouteContext, next: () => Promise<unknown>) => Promise<void>,
    condition?: (ctx: RouteContext) => boolean,
  ) => {
    middlewareRef.current = { handler, condition }
  },
}))

vi.mock('@/features/auth/application/auth-controller', () => ({
  authController: {
    getSession: () => sessionRef.current,
  },
}))

function createContext(url: string): RouteContext {
  return { route: { url }, params: {}, type: 'navigateTo' as never }
}

describe('registerAuthGuard', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    middlewareRef.current = undefined
    sessionRef.current = null
    nextMock.mockResolvedValue(undefined)
    registerAuthGuard()
  })

  it('registers a middleware guarded by the route condition', () => {
    expect(middlewareRef.current).toBeDefined()
    expect(middlewareRef.current?.condition?.(createContext('/pages/chat/index'))).toBe(true)
    expect(middlewareRef.current?.condition?.(createContext('/pages/login/index'))).toBe(false)
  })

  it('redirects to login and skips next when session is missing', async () => {
    sessionRef.current = null
    const ctx = createContext('/pages/me/index')

    await middlewareRef.current?.handler(ctx, nextMock)

    expect(toLoginMock).toHaveBeenCalledWith({ type: 'reLaunch' })
    expect(nextMock).not.toHaveBeenCalled()
  })

  it('continues navigation when session exists', async () => {
    sessionRef.current = { accessToken: 'token' }
    const ctx = createContext('/pages/chat/index')

    await middlewareRef.current?.handler(ctx, nextMock)

    expect(toLoginMock).not.toHaveBeenCalled()
    expect(nextMock).toHaveBeenCalledOnce()
  })
})
