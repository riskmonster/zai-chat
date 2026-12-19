export type MeMenuIconKey = 'info'
type MeMenuTone = 'primary' | 'info' | 'warning' | 'neutral'

interface MeMenuItem {
  id: 'about'
  iconKey: MeMenuIconKey
  tone: MeMenuTone
  label: string
  url: string
}

export interface MeMenuGroup {
  id: string
  items: readonly MeMenuItem[]
}

interface MePageModel {
  displayName: string
  avatarUrl: string | undefined
  avatarFallback: string
  idLabel: string
  metaLabel: string
  groups: readonly MeMenuGroup[]
  isLogoutDialogOpen: boolean
  isLoggingOut: boolean
  isProfileEditOpen: boolean
  profileDraftNickname: string
  profileDraftAvatarUrl: string
  isSavingProfile: boolean
  profileEditError: string
}

interface MePageActions {
  copyUserId: () => void
  openProfileEdit: () => void
  closeProfileEdit: () => void
  changeProfileNickname: (nickname: string) => void
  chooseProfileAvatar: (tempFilePath: string) => void
  saveProfile: () => void
  openLogoutDialog: () => void
  closeLogoutDialog: () => void
  confirmLogout: () => void
}

export interface MePageController {
  model: MePageModel
  actions: MePageActions
}

export const ME_PROFILE_COPY = {
  defaultName: '微信用户',
  idPrefix: 'ID: ',
  joinDatePrefix: '注册于 ',
  idCopied: 'ID 已复制',
  editProfile: '编辑资料',
  profileSaved: '资料已保存',
} as const

export const ME_PROFILE_EDIT_COPY = {
  title: '编辑资料',
  nicknameLabel: '昵称',
  nicknamePlaceholder: '请输入昵称',
  avatarLabel: '头像',
  chooseAvatar: '点击选择微信头像',
  save: '保存',
  cancel: '取消',
  nicknameRequired: '请输入昵称',
  avatarReadFailed: '头像读取失败，请重试',
  saveFailed: '保存失败，请重试',
} as const

const ME_MENU_COPY = {
  about: '关于小翟',
} as const

export const ME_LOGOUT_COPY = {
  logout: '退出登录',
  dialogTitle: '退出当前账号？',
  dialogMessage: '退出后可以再次使用微信登录。',
  cancel: '取消',
  confirm: '退出',
  failed: '退出失败，请重试',
} as const

export const ME_FOOTER_COPY = {
  versionNote: 'Taro React 技术基线 · 4.3.2',
} as const

export function formatJoinDate(createdAt: string): string {
  const date = new Date(createdAt)
  if (Number.isNaN(date.getTime())) {
    return ''
  }
  const year = String(date.getFullYear())
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

export function buildMeMenuGroups(): readonly MeMenuGroup[] {
  return [
    {
      id: 'settings',
      items: [
        {
          id: 'about',
          iconKey: 'info',
          tone: 'neutral',
          label: ME_MENU_COPY.about,
          url: '/package-mine/pages/me/about/index',
        },
      ],
    },
  ]
}
