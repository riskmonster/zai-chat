export enum MeMenuItemId {
  MODEL_SETTINGS = 'model-settings',
  ABOUT = 'about',
}

export type MeMenuIconKey = 'info' | 'settings'
type MeMenuTone = 'primary' | 'info' | 'warning' | 'neutral'

interface MeMenuItem {
  id: MeMenuItemId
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
}

interface MePageActions {
  copyUserId: () => void
  openProfileSoon: () => void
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
  profileComingSoon: '个人信息页即将上线',
} as const

const ME_MENU_COPY = {
  modelSettings: '模型配置',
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
          id: MeMenuItemId.MODEL_SETTINGS,
          iconKey: 'settings',
          tone: 'info',
          label: ME_MENU_COPY.modelSettings,
          url: '/package-mine/pages/me/about/model-settings/index',
        },
        {
          id: MeMenuItemId.ABOUT,
          iconKey: 'info',
          tone: 'neutral',
          label: ME_MENU_COPY.about,
          url: '/package-mine/pages/me/about/index',
        },
      ],
    },
  ]
}
