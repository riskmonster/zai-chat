export type AboutPageStatus = 'loading' | 'ready' | 'error'

interface AboutPageModel {
  status: AboutPageStatus
  title: string
  description: string
  version: string
  content: string
  versionNote: string
  errorMessage: string
}

interface AboutPageActions {
  retry: () => void
  openAssistantChat: () => void
}

export interface AboutPageController {
  model: AboutPageModel
  actions: AboutPageActions
}

/** about 技能 id：与后端 config/prompts/skills/about 对齐 */
const ABOUT_SKILL_ID = 'about'

export const ABOUT_CHAT_ENTRY = {
  url: '/package-chat/pages/chat/detail',
  params: { entry: 'new', skill: ABOUT_SKILL_ID },
} as const

export const ABOUT_PAGE_COPY = {
  versionNote: 'Taro React 技术基线 · 4.3.2',
  loadFailed: '加载失败，请重试',
  retry: '重试',
  chatCta: '去问问小翟',
} as const
