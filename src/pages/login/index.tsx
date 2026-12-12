import type { ReactElement } from 'react'

import '@/styles/pages/login/index.scss'

import { useLogin } from './hooks/useLogin'
import LoginView from './views/login-view'

export default function LoginPage(): ReactElement {
  const { model, actions } = useLogin()

  return (
    <LoginView
      model={model}
      actions={actions}
    />
  )
}
