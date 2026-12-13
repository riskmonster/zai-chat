import Taro, { useDidShow } from '@tarojs/taro'
import { useState } from 'react'
import { useStore } from 'zustand'

import { authController } from '@/shared/auth/auth-controller'
import { APP_PRIVACY } from '@/shared/config/app-legal'
import { toAppError } from '@/shared/lib/errors'

import {
  LOGIN_PAGE_COPY,
  PRIVACY_VERSION,
  type LoginPageController,
} from '../models/login-page.model'
import { createLoginPageStore } from '../store/login-page.store'

export function useLogin(): LoginPageController {
  const [pageStore] = useState(() => createLoginPageStore())
  const hasAcceptedPrivacy = useStore(pageStore, (state) => state.hasAcceptedPrivacy)
  const isSubmitting = useStore(pageStore, (state) => state.isSubmitting)
  const errorMessage = useStore(pageStore, (state) => state.errorMessage)

  useDidShow(() => {
    if (authController.getSession() !== null) {
      // tarojs-router-next 的 formatPath 会给 switchTab url 拼上空 query，
      // 触发微信「url 不支持 queryString」告警，tab 切换直接走 Taro API
      void Taro.switchTab({ url: '/pages/chat/index' })
    }
  })

  const togglePrivacy = (checked: boolean) => {
    pageStore.getState().setHasAcceptedPrivacy(checked)
    if (checked) {
      pageStore.getState().setErrorMessage('')
    }
  }

  const togglePrivacyAgreement = () => {
    const isAccepted = !hasAcceptedPrivacy
    pageStore.getState().setHasAcceptedPrivacy(isAccepted)
    if (isAccepted) {
      pageStore.getState().setErrorMessage('')
    }
  }

  const openPrivacy = () => {
    void Taro.showModal({
      title: APP_PRIVACY.title,
      content: APP_PRIVACY.content,
      showCancel: false,
      confirmText: '知道了',
    })
  }

  const login = () => {
    if (isSubmitting) {
      return
    }
    if (!hasAcceptedPrivacy) {
      pageStore.getState().setErrorMessage(LOGIN_PAGE_COPY.privacyRequired)
      return
    }
    pageStore.getState().setIsSubmitting(true)
    pageStore.getState().setErrorMessage('')
    void authController
      .loginWithWechat(PRIVACY_VERSION)
      .then(async () => {
        await Taro.switchTab({ url: '/pages/chat/index' })
      })
      .catch((error: unknown) => {
        pageStore
          .getState()
          .setErrorMessage(toAppError(error, 'REQUEST_FAILED').message || LOGIN_PAGE_COPY.retry)
      })
      .finally(() => {
        pageStore.getState().setIsSubmitting(false)
      })
  }

  return {
    model: {
      hasAcceptedPrivacy,
      isSubmitting,
      errorMessage,
    },
    actions: {
      togglePrivacy,
      togglePrivacyAgreement,
      openPrivacy,
      login,
    },
  }
}
