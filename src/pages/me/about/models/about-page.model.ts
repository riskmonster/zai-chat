interface AboutPageModel {
  title: string
  description: string
  version: string
  versionNote: string
}

export interface AboutPageController {
  model: AboutPageModel
}

export const ABOUT_PAGE_COPY = {
  title: '小翟 AI',
  description: '面向微信小程序的 AI 聊天助手',
  version: 'v1.0.0',
  versionNote: 'Taro React 技术基线 · 4.3.2',
} as const
