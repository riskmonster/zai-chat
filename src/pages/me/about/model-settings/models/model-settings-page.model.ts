import type {
  ModelConfigDraft,
  ModelConfigState,
  ModelProviderInfo,
} from '@/features/model-config/public'

export type ModelSettingsBusyAction = 'test' | 'connect' | 'remove'

export interface ModelSettingsPageModel {
  phase: ModelConfigState['phase']
  providers: ModelProviderInfo[]
  draft: ModelConfigDraft
  providerName: string
  hasStoredKey: boolean
  keyHint: string
  isEnabled: boolean
  errorMessage: string | null
  isBusy: boolean
  busyAction: ModelSettingsBusyAction | null
  canTest: boolean
  canConnect: boolean
  isProviderSheetOpen: boolean
  isLinked: boolean
}

export interface ModelSettingsPageActions {
  handleProviderSheetOpen: () => void
  handleProviderSheetClose: () => void
  handleProviderSelect: (providerId: string) => void
  handleApiKeyInput: (value: string) => void
  handleTest: () => void
  handleConnect: () => void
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
  apiKeyLabel: 'API Key',
  apiKeyPlaceholder: '输入 API Key',
  apiKeyConfiguredHint: (hint: string) => `已配置（${hint}），留空则保持不变`,
  test: '测试',
  connect: '连接',
  remove: '清除配置',
  loading: '正在加载...',
  loadFailed: '加载失败，请重试',
  retry: '重试',
  testPassed: '测试通过',
  testFailed: '测试失败',
  connectSuccess: '已连接',
  connectFailed: '连接失败，请检查填写内容',
  removeTitle: '清除模型配置？',
  removeMessage: '清除后将无法继续对话，直到重新配置。',
  removeConfirm: '清除',
  cancel: '取消',
  removed: '已清除',
  removeFailed: '清除失败，请重试',
  notConfiguredTitle: '尚未配置模型',
  notConfiguredDescription: '选择供应商并填入 API Key 后即可开始对话。',
} as const
