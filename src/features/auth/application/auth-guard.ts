import { NavigateType, registerMiddleware, Router } from 'tarojs-router-next'

import { authController } from './auth-controller'

const LOGIN_PAGE_PATH = 'pages/login'

/**
 * 注册路由鉴权中间件：未登录时拦截所有非登录页的 Router 跳转。
 * 冷启动与 tabBar 直达不经过路由跳转，由页面级 useRequireAuth 兜底。
 */
export function registerAuthGuard(): void {
  registerMiddleware(
    async (_ctx, next) => {
      if (authController.getSession() === null) {
        await Router.toLogin({ type: NavigateType.reLaunch })
        return
      }
      await next()
    },
    (ctx) => !ctx.route.url.includes(LOGIN_PAGE_PATH),
  )
}
