import { createStore, type StoreApi } from 'zustand'

interface MePageState {
  isLogoutDialogOpen: boolean
  isLoggingOut: boolean
  isProfileEditOpen: boolean
  profileDraftNickname: string
  profileDraftAvatarUrl: string
  isSavingProfile: boolean
  profileEditError: string
  setIsLogoutDialogOpen: (open: boolean) => void
  setIsLoggingOut: (loggingOut: boolean) => void
  openProfileEdit: (nickname: string, avatarUrl: string) => void
  closeProfileEdit: () => void
  setProfileDraftNickname: (nickname: string) => void
  setProfileDraftAvatarUrl: (avatarUrl: string) => void
  setIsSavingProfile: (saving: boolean) => void
  setProfileEditError: (message: string) => void
}

export function createMePageStore(): StoreApi<MePageState> {
  return createStore<MePageState>()((set) => ({
    isLogoutDialogOpen: false,
    isLoggingOut: false,
    isProfileEditOpen: false,
    profileDraftNickname: '',
    profileDraftAvatarUrl: '',
    isSavingProfile: false,
    profileEditError: '',
    setIsLogoutDialogOpen: (isLogoutDialogOpen) => {
      set({ isLogoutDialogOpen })
    },
    setIsLoggingOut: (isLoggingOut) => {
      set({ isLoggingOut })
    },
    openProfileEdit: (nickname, avatarUrl) => {
      set({
        isProfileEditOpen: true,
        profileDraftNickname: nickname,
        profileDraftAvatarUrl: avatarUrl,
        profileEditError: '',
      })
    },
    closeProfileEdit: () => {
      set({ isProfileEditOpen: false, profileEditError: '' })
    },
    setProfileDraftNickname: (profileDraftNickname) => {
      set({ profileDraftNickname })
    },
    setProfileDraftAvatarUrl: (profileDraftAvatarUrl) => {
      set({ profileDraftAvatarUrl })
    },
    setIsSavingProfile: (isSavingProfile) => {
      set({ isSavingProfile })
    },
    setProfileEditError: (profileEditError) => {
      set({ profileEditError })
    },
  }))
}
