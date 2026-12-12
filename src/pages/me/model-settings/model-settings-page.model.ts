import type {
  ModelConfigDraft,
  ModelConfigState,
  ModelProviderInfo,
} from '@/features/model-config/public'

export interface ModelSettingsPageModel {
  phase: ModelConfigState['phase']
  providers: ModelProviderInfo[]
  draft: ModelConfigDraft
  providerName: string
  requiresBaseUrl: boolean
  hasStoredKey: boolean
  keyHint: string
  isEnabled: boolean
  errorMessage: string | null
  isBusy: boolean
}

export interface ModelSettingsPageActions {
  handleProviderConfirm: (providerId: string) => void
  handleModelInput: (value: string) => void
  handleApiBaseInput: (value: string) => void
  handleApiKeyInput: (value: string) => void
  handleSave: () => void
  handleVerify: () => void
  handleRemove: () => void
  handleRetry: () => void
}

export interface ModelSettingsPageController {
  model: ModelSettingsPageModel
  actions: ModelSettingsPageActions
}

export const MODEL_SETTINGS_PAGE_COPY = {
  providerLabel: '模型供应商',
  providerPlaceholder: '请选择供应商',
  modelLabel: '模型名称',
  modelPlaceholder: '例如 deepseek-chat',
  apiBaseLabel: '服务地址',
  apiBasePlaceholder: 'https://your-llm-endpoint.com/v1',
  apiKeyLabel: 'API Key',
  apiKeyPlaceholder: '输入 API Key',
  apiKeyConfiguredHint: (hint: string) => `已配置（${hint}），留空则保持不变`,
  save: '保存配置',
  verify: '验证密钥',
  remove: '清除配置',
  loading: '正在加载...',
  loadFailed: '加载失败，请重试',
  retry: '重试',
  saveSuccess: '已保存',
  saveFailed: '保存失败，请检查填写内容',
  verifySuccess: '验证通过',
  verifyFailed: '验证失败',
  removeTitle: '清除模型配置？',
  removeMessage: '清除后将无法继续对话，直到重新配置。',
  removeConfirm: '清除',
  cancel: '取消',
  removed: '已清除',
  removeFailed: '清除失败，请重试',
  notConfiguredTitle: '尚未配置模型',
  notConfiguredDescription: '选择供应商并填入 API Key 后即可开始对话。',
} as const
