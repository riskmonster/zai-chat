import Taro, { useDidShow } from '@tarojs/taro'
import { useState } from 'react'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/features/auth/public'
import {
  findProvider,
  isDraftComplete,
  modelConfigController,
  useModelConfigStore,
} from '@/features/model-config/public'

import {
  MODEL_SETTINGS_PAGE_COPY,
  type ModelSettingsBusyAction,
  type ModelSettingsPageController,
} from '../models/model-settings-page.model'
import { createModelSettingsPageStore } from '../store/model-settings-page.store'

export function useModelSettingsPage(): ModelSettingsPageController {
  const user = useRequireAuth()
  const phase = useModelConfigStore((state) => state.phase)
  const providers = useModelConfigStore((state) => state.providers)
  const config = useModelConfigStore((state) => state.config)
  const draft = useModelConfigStore((state) => state.draft)
  const error = useModelConfigStore((state) => state.error)
  const [pageStore] = useState(() => createModelSettingsPageStore())
  const busyAction = useStore(pageStore, (state) => state.busyAction)
  const isProviderSheetOpen = useStore(pageStore, (state) => state.isProviderSheetOpen)
  const isVerified = useStore(pageStore, (state) => state.isVerified)

  useDidShow(() => {
    if (user === null) {
      return
    }
    void modelConfigController.load()
  })

  const selectedProvider = findProvider(providers, draft.provider)
  // 极简表单仅支持内置供应商：requiresBaseUrl 的供应商缺少默认模型/地址，无法仅凭 API Key 配置
  const selectableProviders = providers.filter((provider) => !provider.requiresBaseUrl)
  const isBusy = busyAction !== null
  const hasStoredKey = config?.hasApiKey ?? false

  const runBusy = async (action: ModelSettingsBusyAction, task: () => Promise<void>) => {
    if (isBusy) {
      return
    }
    pageStore.getState().setBusyAction(action)
    try {
      await task()
    } finally {
      pageStore.getState().setBusyAction(null)
    }
  }

  const handleTest = () => {
    void runBusy('test', async () => {
      const result = await modelConfigController.verify()
      if (result === null) {
        return
      }
      pageStore.getState().setIsVerified(result.ok)
      await Taro.showToast({
        title: result.ok
          ? MODEL_SETTINGS_PAGE_COPY.testPassed
          : MODEL_SETTINGS_PAGE_COPY.testFailed,
        icon: 'none',
      })
    })
  }

  const handleConnect = () => {
    void runBusy('connect', async () => {
      const didSave = await modelConfigController.save()
      // 保存成功后服务端配置已变更，之前的验证结果失效，需重新测试
      if (didSave) {
        pageStore.getState().setIsVerified(false)
      }
      await Taro.showToast({
        title: didSave
          ? MODEL_SETTINGS_PAGE_COPY.connectSuccess
          : MODEL_SETTINGS_PAGE_COPY.connectFailed,
        icon: 'none',
      })
    })
  }

  const handleRemove = () => {
    void Taro.showModal({
      title: MODEL_SETTINGS_PAGE_COPY.removeTitle,
      content: MODEL_SETTINGS_PAGE_COPY.removeMessage,
      confirmText: MODEL_SETTINGS_PAGE_COPY.removeConfirm,
      cancelText: MODEL_SETTINGS_PAGE_COPY.cancel,
      confirmColor: '#ee0a24',
    }).then((result) => {
      if (!result.confirm) {
        return
      }
      void runBusy('remove', async () => {
        const didRemove = await modelConfigController.remove()
        if (didRemove) {
          pageStore.getState().setIsVerified(false)
        }
        await Taro.showToast({
          title: didRemove
            ? MODEL_SETTINGS_PAGE_COPY.removed
            : MODEL_SETTINGS_PAGE_COPY.removeFailed,
          icon: 'none',
        })
      })
    })
  }

  return {
    model: {
      phase,
      providers: selectableProviders,
      draft,
      providerName: selectedProvider?.name ?? MODEL_SETTINGS_PAGE_COPY.providerPlaceholder,
      hasStoredKey,
      keyHint: config?.keyHint ?? '',
      isEnabled: config?.isEnabled ?? false,
      errorMessage: error?.message ?? null,
      isBusy,
      busyAction,
      canTest: hasStoredKey && !isBusy,
      canConnect: isDraftComplete(draft, selectedProvider) && !isBusy,
      isProviderSheetOpen,
      isLinked: isVerified && hasStoredKey,
    },
    actions: {
      handleProviderSheetOpen: () => {
        pageStore.getState().setIsProviderSheetOpen(true)
      },
      handleProviderSheetClose: () => {
        pageStore.getState().setIsProviderSheetOpen(false)
      },
      handleProviderSelect: (providerId) => {
        pageStore.getState().setIsProviderSheetOpen(false)
        pageStore.getState().setIsVerified(false)
        useModelConfigStore.getState().selectProvider(providerId)
      },
      handleApiKeyInput: (value) => {
        pageStore.getState().setIsVerified(false)
        useModelConfigStore.getState().updateDraft({ apiKey: value })
      },
      handleTest,
      handleConnect,
      handleRemove,
      handleRetry: () => {
        void modelConfigController.load()
      },
    },
  }
}
