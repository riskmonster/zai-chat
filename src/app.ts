import type { PropsWithChildren, ReactNode } from 'react'

import { registerAuthGuard } from '@/shared/auth/auth-guard'
import { authController } from '@/shared/auth/auth-controller'
import { clearAuthSession, getAuthAccessToken } from '@/shared/auth/auth-store'
import { configureApiClient } from '@/shared/api/openapi-request'
import { NavigateType, Router } from 'tarojs-router-next'

import '@taroify/core/action-sheet/style/index.js'
import '@taroify/core/avatar/style/index.js'
import '@taroify/core/badge/style/index.js'
import '@taroify/core/button/style/index.js'
import '@taroify/core/cascader/style/index.js'
import '@taroify/core/cell/style/index.js'
import '@taroify/core/checkbox/style/index.js'
import '@taroify/core/dialog/style/index.js'
import '@taroify/core/divider/style/index.js'
import '@taroify/core/empty/style/index.js'
import '@taroify/core/field/style/index.js'
import '@taroify/core/flex/style/index.js'
import '@taroify/core/form/style/index.js'
import '@taroify/core/input/style/index.js'
import '@taroify/core/list/style/index.js'
import '@taroify/core/loading/style/index.js'
import '@taroify/core/popup/style/index.js'
import '@taroify/core/progress/style/index.js'
import '@taroify/core/safe-area/style/index.js'
import '@taroify/core/search/style/index.js'
import '@taroify/core/skeleton/style/index.js'
import '@taroify/core/swipe-cell/style/index.js'
import '@taroify/core/tag/style/index.js'
import '@taroify/core/textarea/style/index.js'
import '@taroify/core/tour/style/index.js'
import '@taroify/icons/style/index.js'
import '@/styles/app.scss'

configureApiClient({
  getAccessToken: getAuthAccessToken,
  ensureAccessToken: () => authController.ensureAccessToken(),
  onUnauthorized: () => {
    clearAuthSession()
    void Router.toLogin({ type: NavigateType.reLaunch })
  },
})

registerAuthGuard()

function App({ children }: PropsWithChildren): ReactNode {
  // children 是将要会渲染的页面
  return children
}

export default App
