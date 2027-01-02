import Taro, { useDidShow } from '@tarojs/taro'
import { useState } from 'react'
import { NavigateType, Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { authController } from '@/shared/auth/auth-controller'
import { useRequireAuth } from '@/shared/auth/auth-hooks'
import { toAppError } from '@/shared/lib/errors'

import { updateProfile } from '../services/profile.service'
import { clearChatHistory } from '../services/history.service'

import {
  buildMeMenuGroups,
  formatJoinDate,
  ME_CLEAR_HISTORY_COPY,
  ME_LOGOUT_COPY,
  ME_PROFILE_COPY,
  ME_PROFILE_EDIT_COPY,
  type MePageController,
} from '../models/me-page.model'
import { createMePageStore } from '../store/me-page.store'

const USER_ID_LABEL_LENGTH = 8
const AVATAR_DATA_URL_PREFIX = 'data:image/jpeg;base64,'

function readFileAsBase64(filePath: string): Promise<string> {
  return new Promise((resolve, reject) => {
    Taro.getFileSystemManager().readFile({
      filePath,
      encoding: 'base64',
      success: (result) => {
        resolve(typeof result.data === 'string' ? result.data : '')
      },
      fail: () => {
        reject(new Error('readFile failed'))
      },
    })
  })
}

export function useMePage(): MePageController {
  const user = useRequireAuth()
  const [pageStore] = useState(() => createMePageStore())
  const isLogoutDialogOpen = useStore(pageStore, (state) => state.isLogoutDialogOpen)
  const isLoggingOut = useStore(pageStore, (state) => state.isLoggingOut)
  const isClearHistoryDialogOpen = useStore(pageStore, (state) => state.isClearHistoryDialogOpen)
  const isClearingHistory = useStore(pageStore, (state) => state.isClearingHistory)
  const isProfileEditOpen = useStore(pageStore, (state) => state.isProfileEditOpen)
  const profileDraftNickname = useStore(pageStore, (state) => state.profileDraftNickname)
  const profileDraftAvatarUrl = useStore(pageStore, (state) => state.profileDraftAvatarUrl)
  const isSavingProfile = useStore(pageStore, (state) => state.isSavingProfile)
  const profileEditError = useStore(pageStore, (state) => state.profileEditError)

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

  const openProfileEdit = () => {
    pageStore.getState().openProfileEdit(user?.nickname ?? '', user?.avatarUrl ?? '')
  }

  const closeProfileEdit = () => {
    pageStore.getState().closeProfileEdit()
  }

  const changeProfileNickname = (nickname: string) => {
    pageStore.getState().setProfileDraftNickname(nickname)
  }

  const chooseProfileAvatar = (tempFilePath: string) => {
    void readFileAsBase64(tempFilePath)
      .then((base64) => {
        if (base64.length === 0) {
          throw new Error('empty avatar file')
        }
        pageStore.getState().setProfileDraftAvatarUrl(`${AVATAR_DATA_URL_PREFIX}${base64}`)
        pageStore.getState().setProfileEditError('')
      })
      .catch(() => {
        pageStore.getState().setProfileEditError(ME_PROFILE_EDIT_COPY.avatarReadFailed)
      })
  }

  const saveProfile = () => {
    const nickname = profileDraftNickname.trim()
    if (nickname.length === 0) {
      pageStore.getState().setProfileEditError(ME_PROFILE_EDIT_COPY.nicknameRequired)
      return
    }
    if (isSavingProfile) {
      return
    }
    pageStore.getState().setIsSavingProfile(true)
    pageStore.getState().setProfileEditError('')
    void updateProfile({
      nickname,
      ...(profileDraftAvatarUrl.length > 0 ? { avatarData: profileDraftAvatarUrl } : {}),
    })
      .then(() => authController.refreshUser())
      .then(() => {
        pageStore.getState().closeProfileEdit()
        void Taro.showToast({ title: ME_PROFILE_COPY.profileSaved, icon: 'none' })
      })
      .catch((error: unknown) => {
        pageStore
          .getState()
          .setProfileEditError(
            toAppError(error, 'REQUEST_FAILED').message || ME_PROFILE_EDIT_COPY.saveFailed,
          )
      })
      .finally(() => {
        pageStore.getState().setIsSavingProfile(false)
      })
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

  const openClearHistoryDialog = () => {
    if (!isClearingHistory) {
      pageStore.getState().setIsClearHistoryDialogOpen(true)
    }
  }

  const closeClearHistoryDialog = () => {
    if (!isClearingHistory) {
      pageStore.getState().setIsClearHistoryDialogOpen(false)
    }
  }

  const confirmClearHistory = () => {
    if (isClearingHistory) {
      return
    }
    pageStore.getState().setIsClearHistoryDialogOpen(false)
    pageStore.getState().setIsClearingHistory(true)
    void clearChatHistory()
      .then(() => {
        void Taro.showToast({ title: ME_CLEAR_HISTORY_COPY.cleared, icon: 'none' })
      })
      .catch(() => {
        void Taro.showToast({ title: ME_CLEAR_HISTORY_COPY.failed, icon: 'none' })
      })
      .finally(() => {
        pageStore.getState().setIsClearingHistory(false)
      })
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
      isClearHistoryDialogOpen,
      isClearingHistory,
      isProfileEditOpen,
      profileDraftNickname,
      profileDraftAvatarUrl,
      isSavingProfile,
      profileEditError,
    },
    actions: {
      copyUserId,
      openProfileEdit,
      closeProfileEdit,
      changeProfileNickname,
      chooseProfileAvatar,
      saveProfile,
      openLogoutDialog,
      closeLogoutDialog,
      confirmLogout,
      openClearHistoryDialog,
      closeClearHistoryDialog,
      confirmClearHistory,
    },
  }
}
