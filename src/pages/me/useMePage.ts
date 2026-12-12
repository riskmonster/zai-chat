import Taro, { useDidShow } from '@tarojs/taro'
import { useState } from 'react'

import { authController, useAuthUser } from '@/features/auth/public'

import { ME_PAGE_COPY, type MePageController } from './me-page.model'

export function useMePage(): MePageController {
  const user = useAuthUser()
  const [isLogoutDialogOpen, setIsLogoutDialogOpen] = useState(false)
  const [isLoggingOut, setIsLoggingOut] = useState(false)
  const normalizedName = user?.nickname.trim() ?? ''
  const displayName = normalizedName.length > 0 ? normalizedName : ME_PAGE_COPY.defaultName

  useDidShow(() => {
    if (user === null) {
      void Taro.reLaunch({ url: '/pages/login/index' })
    }
  })

  const openPrivacy = () => {
    void Taro.showModal({
      title: ME_PAGE_COPY.privacy,
      content: ME_PAGE_COPY.privacyContent,
      showCancel: false,
      confirmText: '知道了',
    })
  }

  const openModelSettings = () => {
    void Taro.navigateTo({ url: '/pages/me/model-settings/index' })
  }

  const openAbout = () => {
    void Taro.showModal({
      title: ME_PAGE_COPY.about,
      content: ME_PAGE_COPY.aboutContent,
      showCancel: false,
      confirmText: '知道了',
    })
  }

  const openLogoutDialog = () => {
    if (!isLoggingOut) {
      setIsLogoutDialogOpen(true)
    }
  }

  const closeLogoutDialog = () => {
    if (!isLoggingOut) {
      setIsLogoutDialogOpen(false)
    }
  }

  const confirmLogout = () => {
    if (isLoggingOut) {
      return
    }
    setIsLogoutDialogOpen(false)
    setIsLoggingOut(true)
    void (async () => {
      try {
        await authController.logout()
      } catch {
        await Taro.showToast({ title: ME_PAGE_COPY.logoutFailed, icon: 'none' })
      } finally {
        setIsLoggingOut(false)
        await Taro.reLaunch({ url: '/pages/login/index' })
      }
    })()
  }

  return {
    model: {
      displayName,
      avatarUrl: user?.avatarUrl,
      avatarFallback: Array.from(displayName)[0] ?? 'AI',
      isLogoutDialogOpen,
      isLoggingOut,
    },
    actions: {
      openPrivacy,
      openAbout,
      openModelSettings,
      openLogoutDialog,
      closeLogoutDialog,
      confirmLogout,
    },
  }
}
