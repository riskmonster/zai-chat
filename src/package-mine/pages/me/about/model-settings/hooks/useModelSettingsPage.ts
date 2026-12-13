import Taro, { useDidShow } from '@tarojs/taro'
import { useState } from 'react'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'

import { useModelConfig } from '@/pages/me/hooks/useModelConfig'
import { findProvider, isDraftComplete, isDraftDirty } from '@/pages/me/models/model-config.model'
import {
  MODEL_SETTINGS_PAGE_COPY,
  type ModelSettingsBusyAction,
  type ModelSettingsPageController,
} from '../models/model-settings-page.model'
import { createModelSettingsPageStore } from '../store/model-settings-page.store'

export function useModelSettingsPage(): ModelSettingsPageController {
  const user = useRequireAuth()
  const modelConfig = useModelConfig()
  const { phase, providers, config, draft, error } = modelConfig.state
  const [pageStore] = useState(() => createModelSettingsPageStore())
  const busyAction = useStore(pageStore, (state) => state.busyAction)
  const isProviderSheetOpen = useStore(pageStore, (state) => state.isProviderSheetOpen)
  const isVerified = useStore(pageStore, (state) => state.isVerified)

  useDidShow(() => {
    if (user === null) {
      return
    }
    void modelConfig.actions.load()
  })

  const selectedProvider = findProvider(providers, draft.provider)
  // 极简表单仅支持内置供应商：requiresBaseUrl 的供应商缺少默认模型/地址，无法仅凭 API Key 配置
  const selectableProviders = providers.filter((provider) => !provider.requiresBaseUrl)
  const isBusy = busyAction !== null
  const hasConfig = config !== null
  const canUseManagedKey = selectedProvider?.managedKeyAvailable === true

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
      const result = await modelConfig.actions.verify()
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
      const didSave = await modelConfig.actions.save()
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
        const didRemove = await modelConfig.actions.remove()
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
      hasConfig,
      canUseManagedKey,
      keyHint: config?.keyHint ?? '',
      isEnabled: config?.isEnabled ?? false,
      errorMessage: error?.message ?? null,
      isBusy,
      busyAction,
      canTest: hasConfig && !isBusy && !isDraftDirty(draft, config),
      canConnect: isDraftComplete(draft, selectedProvider) && !isBusy,
      isProviderSheetOpen,
      isLinked: isVerified && hasConfig,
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
        modelConfig.actions.selectProvider(providerId)
      },
      handleManagedKeyToggle: (checked) => {
        pageStore.getState().setIsVerified(false)
        modelConfig.actions.updateDraft({ useManagedKey: checked })
      },
      handleApiKeyInput: (value) => {
        pageStore.getState().setIsVerified(false)
        modelConfig.actions.updateDraft({ apiKey: value })
      },
      handleTest,
      handleConnect,
      handleRemove,
      handleRetry: () => {
        void modelConfig.actions.load()
      },
    },
  }
}
