import Taro, { useDidShow } from '@tarojs/taro'
import { useState } from 'react'
import { NavigateType, Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { authController } from '@/shared/auth/auth-controller'
import { useRequireAuth } from '@/shared/auth/auth-hooks'

import {
  buildMeMenuGroups,
  formatJoinDate,
  ME_LOGOUT_COPY,
  ME_PROFILE_COPY,
  type MePageController,
} from '../models/me-page.model'
import { createMePageStore } from '../store/me-page.store'

const USER_ID_LABEL_LENGTH = 8

export function useMePage(): MePageController {
  const user = useRequireAuth()
  const [pageStore] = useState(() => createMePageStore())
  const isLogoutDialogOpen = useStore(pageStore, (state) => state.isLogoutDialogOpen)
  const isLoggingOut = useStore(pageStore, (state) => state.isLoggingOut)

  useDidShow(() => {
    void authController.refreshUser().catch(() => undefined)
  })
  const normalizedName = user?.nickname.trim() ?? ''
  const displayName = normalizedName.length > 0 ? normalizedName : ME_PROFILE_COPY.defaultName
  const idLabel =
    user === null ? '' : `${ME_PROFILE_COPY.idPrefix}${user.id.slice(0, USER_ID_LABEL_LENGTH)}`
  const joinDate = user === null ? '' : formatJoinDate(user.createdAt)
  const metaLabel = joinDate.length > 0 ? `${ME_PROFILE_COPY.joinDatePrefix}${joinDate}` : ''

  const copyUserId = () => {
    if (user === null) {
      return
    }
    void Taro.setClipboardData({ data: user.id }).then(() => {
      void Taro.showToast({ title: ME_PROFILE_COPY.idCopied, icon: 'none' })
    })
  }

  const openProfileSoon = () => {
    void Taro.showToast({ title: ME_PROFILE_COPY.profileComingSoon, icon: 'none' })
  }

  const openLogoutDialog = () => {
    if (!isLoggingOut) {
      pageStore.getState().setIsLogoutDialogOpen(true)
    }
  }

  const closeLogoutDialog = () => {
    if (!isLoggingOut) {
      pageStore.getState().setIsLogoutDialogOpen(false)
    }
  }

  const confirmLogout = () => {
    if (isLoggingOut) {
      return
    }
    pageStore.getState().setIsLogoutDialogOpen(false)
    pageStore.getState().setIsLoggingOut(true)
    void (async () => {
      try {
        await authController.logout()
      } catch {
        await Taro.showToast({ title: ME_LOGOUT_COPY.failed, icon: 'none' })
      } finally {
        pageStore.getState().setIsLoggingOut(false)
        await Router.toLogin({ type: NavigateType.reLaunch })
      }
    })()
  }

  return {
    model: {
      displayName,
      avatarUrl: user?.avatarUrl,
      avatarFallback: Array.from(displayName)[0] ?? 'AI',
      idLabel,
      metaLabel,
      groups: buildMeMenuGroups(),
      isLogoutDialogOpen,
      isLoggingOut,
    },
    actions: {
      copyUserId,
      openProfileSoon,
      openLogoutDialog,
      closeLogoutDialog,
      confirmLogout,
    },
  }
}
