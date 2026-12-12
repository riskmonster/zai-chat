import { useDidShow } from '@tarojs/taro'
import { NavigateType, Router } from 'tarojs-router-next'

import type { AuthUser } from '../model/auth-types'
import { useAuthStore } from '../store/auth-store'

function useAuthUser(): AuthUser | null {
  return useAuthStore((state) => state.session?.user ?? null)
}

/**
 * 页面级鉴权守卫：订阅会话并在每次页面 show 时重定向未登录用户。
 * 覆盖冷启动与 tabBar 直达等不经过路由中间件的入口；
 * Router.* 跳转另由 app.ts 注册的鉴权中间件拦截。
 */
export function useRequireAuth(): AuthUser | null {
  const user = useAuthUser()

  useDidShow(() => {
    if (user === null) {
      void Router.toLogin({ type: NavigateType.reLaunch })
    }
  })

  return user
}
