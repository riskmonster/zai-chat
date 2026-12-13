import type {
  ModelConfigDraft,
  ModelConfigLoadPhase,
  ModelProviderInfo,
} from '@/pages/me/models/model-config.model'

export type ModelSettingsBusyAction = 'test' | 'connect' | 'remove'

interface ModelSettingsPageModel {
  phase: ModelConfigLoadPhase
  providers: ModelProviderInfo[]
  draft: ModelConfigDraft
  providerName: string
  hasConfig: boolean
  canUseManagedKey: boolean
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

interface ModelSettingsPageActions {
  handleProviderSheetOpen: () => void
  handleProviderSheetClose: () => void
  handleProviderSelect: (providerId: string) => void
  handleManagedKeyToggle: (checked: boolean) => void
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
  managedKeyLabel: '使用平台模型',
  managedKeyHint: '免配置 API Key，对话内容将发送至模型服务商',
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
  notConfiguredDescription: '选择供应商后勾选平台模型，或填入自己的 API Key，即可开始对话。',
} as const
