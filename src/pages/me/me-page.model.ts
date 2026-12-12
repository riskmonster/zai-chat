interface MePageModel {
  displayName: string
  avatarUrl: string | undefined
  avatarFallback: string
  isLogoutDialogOpen: boolean
  isLoggingOut: boolean
}

interface MePageActions {
  openPrivacy: () => void
  openAbout: () => void
  openModelSettings: () => void
  openLogoutDialog: () => void
  closeLogoutDialog: () => void
  confirmLogout: () => void
}

export interface MePageController {
  model: MePageModel
  actions: MePageActions
}

export const ME_PAGE_COPY = {
  defaultName: '微信用户',
  connected: '微信账号已连接',
  dataSection: '对话数据',
  dataTitle: '消息自动保存',
  dataDescription: '历史对话会安全保存在云端',
  appSection: '应用设置',
  modelSettings: '模型设置',
  modelSettingsBrief: '管理模型供应商与 API Key',
  privacy: '隐私政策',
  privacyContent: '我们仅使用微信身份完成登录，并保存你发送的消息以继续历史对话。',
  about: '关于小翟 AI',
  aboutContent: '小翟 AI 是一个面向微信小程序的 AI 聊天助手。',
  logout: '退出登录',
  logoutDialogTitle: '退出当前账号？',
  logoutDialogMessage: '退出后可以再次使用微信登录。',
  cancel: '取消',
  confirm: '退出',
  logoutFailed: '退出失败，请重试',
  version: 'v1.0.0',
  versionNote: 'Taro React 技术基线 · 4.3.2',
} as const
