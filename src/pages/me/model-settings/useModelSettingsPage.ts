import Taro, { useDidShow } from '@tarojs/taro'
import { useSyncExternalStore, useState } from 'react'

import { useAuthUser } from '@/features/auth/public'
import { findProvider, modelConfigController } from '@/features/model-config/public'

import {
  MODEL_SETTINGS_PAGE_COPY,
  type ModelSettingsPageController,
} from './model-settings-page.model'

export function useModelSettingsPage(): ModelSettingsPageController {
  const user = useAuthUser()
  const state = useSyncExternalStore(
    (listener) => modelConfigController.subscribe(listener),
    () => modelConfigController.getState(),
  )
  const [isBusy, setIsBusy] = useState(false)

  useDidShow(() => {
    if (user === null) {
      void Taro.reLaunch({ url: '/pages/login/index' })
      return
    }
    void modelConfigController.load()
  })

  const selectedProvider = findProvider(state.providers, state.draft.provider)
  const config = state.config

  const runBusy = async (task: () => Promise<void>) => {
    if (isBusy) {
      return
    }
    setIsBusy(true)
    try {
      await task()
    } finally {
      setIsBusy(false)
    }
  }

  const handleSave = () => {
    void runBusy(async () => {
      const didSave = await modelConfigController.save()
      await Taro.showToast({
        title: didSave ? MODEL_SETTINGS_PAGE_COPY.saveSuccess : MODEL_SETTINGS_PAGE_COPY.saveFailed,
        icon: 'none',
      })
    })
  }

  const handleVerify = () => {
    void runBusy(async () => {
      const result = await modelConfigController.verify()
      if (result === null) {
        return
      }
      await Taro.showToast({
        title: result.ok
          ? MODEL_SETTINGS_PAGE_COPY.verifySuccess
          : MODEL_SETTINGS_PAGE_COPY.verifyFailed,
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
      void runBusy(async () => {
        const didRemove = await modelConfigController.remove()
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
      phase: state.phase,
      providers: state.providers,
      draft: state.draft,
      providerName: selectedProvider?.name ?? MODEL_SETTINGS_PAGE_COPY.providerPlaceholder,
      requiresBaseUrl: selectedProvider?.requiresBaseUrl ?? false,
      hasStoredKey: config?.hasApiKey ?? false,
      keyHint: config?.keyHint ?? '',
      isEnabled: config?.isEnabled ?? false,
      errorMessage: state.error?.message ?? null,
      isBusy,
    },
    actions: {
      handleProviderConfirm: (providerId) => {
        modelConfigController.selectProvider(providerId)
      },
      handleModelInput: (value) => {
        modelConfigController.updateDraft({ model: value })
      },
      handleApiBaseInput: (value) => {
        modelConfigController.updateDraft({ apiBase: value })
      },
      handleApiKeyInput: (value) => {
        modelConfigController.updateDraft({ apiKey: value })
      },
      handleSave,
      handleVerify,
      handleRemove,
      handleRetry: () => {
        void modelConfigController.load()
      },
    },
  }
}
