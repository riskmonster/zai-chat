export const PRIVACY_VERSION = '2026-11'

export interface LoginPageModel {
  hasAcceptedPrivacy: boolean
  isSubmitting: boolean
  errorMessage: string
}

export interface LoginPageActions {
  togglePrivacy: (checked: boolean) => void
  togglePrivacyAgreement: () => void
  openPrivacy: () => void
  login: () => void
}

export interface LoginPageController {
  model: LoginPageModel
  actions: LoginPageActions
}

export const LOGIN_PAGE_COPY = {
  brand: '小翟智聊',
  title: '让每一个想法，都有回应',
  description: '随时提问、整理思路，让对话自然发生。',
  privacyPrefix: '我已阅读并同意',
  privacyLink: '《隐私政策》',
  privacyRequired: '请先阅读并同意《隐私政策》',
  login: '微信授权登录',
  submitting: '正在登录',
  retry: '登录失败，请重试',
  footnote: '微信授权仅用于身份识别与同步你的对话',
} as const
