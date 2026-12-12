import type { PropsWithChildren, ReactNode } from 'react'

import { clearAuthSession, getAuthAccessToken } from '@/features/auth/public'
import { configureApiClient } from '@/shared/api/openapi-request'

import '@taroify/core/action-sheet/style/index.js'
import '@taroify/core/avatar/style/index.js'
import '@taroify/core/button/style/index.js'
import '@taroify/core/cell/style/index.js'
import '@taroify/core/checkbox/style/index.js'
import '@taroify/core/dialog/style/index.js'
import '@taroify/core/divider/style/index.js'
import '@taroify/core/safe-area/style/index.js'
import '@taroify/core/skeleton/style/index.js'
import '@taroify/core/tag/style/index.js'
import '@taroify/core/textarea/style/index.js'
import '@taroify/icons/style/index.js'
import './app.scss'

configureApiClient({
  getAccessToken: getAuthAccessToken,
  onUnauthorized: clearAuthSession,
})

function App({ children }: PropsWithChildren): ReactNode {
  // children 是将要会渲染的页面
  return children
}

export default App
