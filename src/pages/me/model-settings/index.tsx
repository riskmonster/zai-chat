import type { ReactElement } from 'react'

import { Button, Cell, CellGroup, Input, Loading, Picker, Text, View } from '@/shared/ui/shell'

import { MODEL_SETTINGS_PAGE_COPY } from './model-settings-page.model'
import { useModelSettingsPage } from './useModelSettingsPage'

import './index.scss'

export default function ModelSettingsPage(): ReactElement {
  const { model, actions } = useModelSettingsPage()
  const providerColumns = model.providers.map((provider) => ({
    text: provider.name,
    value: provider.provider,
  }))

  return (
    <View className='model-settings-page'>
      {model.phase === 'loading' || model.phase === 'idle' ? (
        <View className='model-settings-loading'>
          <Loading type='spinner' />
          <Text className='model-settings-loading__text'>{MODEL_SETTINGS_PAGE_COPY.loading}</Text>
        </View>
      ) : null}

      {model.phase === 'error' ? (
        <View className='model-settings-error'>
          <Text className='model-settings-error__copy'>
            {model.errorMessage ?? MODEL_SETTINGS_PAGE_COPY.loadFailed}
          </Text>
          <Button
            className='model-settings-error__retry'
            variant='text'
            size='small'
            onClick={actions.handleRetry}
          >
            {MODEL_SETTINGS_PAGE_COPY.retry}
          </Button>
        </View>
      ) : null}

      {model.phase === 'ready' ? (
        <>
          {!model.hasStoredKey ? (
            <View className='model-settings-hint'>
              <Text className='model-settings-hint__title'>
                {MODEL_SETTINGS_PAGE_COPY.notConfiguredTitle}
              </Text>
              <Text className='model-settings-hint__description'>
                {MODEL_SETTINGS_PAGE_COPY.notConfiguredDescription}
              </Text>
            </View>
          ) : null}

          <CellGroup
            className='model-settings-group'
            bordered={false}
            inset
          >
            <Picker
              columns={providerColumns}
              columnsFieldNames={{ label: 'text', value: 'value' }}
              value={model.draft.provider ?? ''}
              onConfirm={(values) => {
                const providerId = Array.isArray(values) ? values[0] : values
                if (typeof providerId === 'string' && providerId.length > 0) {
                  actions.handleProviderConfirm(providerId)
                }
              }}
            >
              <Cell
                extra={model.providerName}
                isLink
                title={MODEL_SETTINGS_PAGE_COPY.providerLabel}
              />
            </Picker>
          </CellGroup>

          <CellGroup
            className='model-settings-group'
            bordered={false}
            inset
          >
            <View className='model-settings-field'>
              <Text className='model-settings-field__label'>
                {MODEL_SETTINGS_PAGE_COPY.modelLabel}
              </Text>
              <Input
                className='model-settings-field__input'
                placeholder={MODEL_SETTINGS_PAGE_COPY.modelPlaceholder}
                value={model.draft.model}
                onInput={(event) => {
                  actions.handleModelInput(event.detail.value)
                }}
              />
            </View>

            {model.requiresBaseUrl ? (
              <View className='model-settings-field'>
                <Text className='model-settings-field__label'>
                  {MODEL_SETTINGS_PAGE_COPY.apiBaseLabel}
                </Text>
                <Input
                  className='model-settings-field__input'
                  placeholder={MODEL_SETTINGS_PAGE_COPY.apiBasePlaceholder}
                  value={model.draft.apiBase}
                  onInput={(event) => {
                    actions.handleApiBaseInput(event.detail.value)
                  }}
                />
              </View>
            ) : null}

            <View className='model-settings-field'>
              <Text className='model-settings-field__label'>
                {MODEL_SETTINGS_PAGE_COPY.apiKeyLabel}
              </Text>
              <Input
                className='model-settings-field__input'
                password
                placeholder={
                  model.hasStoredKey
                    ? MODEL_SETTINGS_PAGE_COPY.apiKeyConfiguredHint(model.keyHint)
                    : MODEL_SETTINGS_PAGE_COPY.apiKeyPlaceholder
                }
                value={model.draft.apiKey}
                onInput={(event) => {
                  actions.handleApiKeyInput(event.detail.value)
                }}
              />
            </View>
          </CellGroup>

          {model.errorMessage !== null && model.errorMessage.length > 0 ? (
            <Text className='model-settings-form-error'>{model.errorMessage}</Text>
          ) : null}

          <View className='model-settings-actions'>
            <Button
              block
              className='model-settings-save'
              color='primary'
              disabled={model.isBusy}
              loading={model.isBusy}
              onClick={actions.handleSave}
            >
              {MODEL_SETTINGS_PAGE_COPY.save}
            </Button>
            <View className='model-settings-secondary'>
              <Button
                className='model-settings-verify'
                variant='outlined'
                disabled={model.isBusy || !model.hasStoredKey}
                onClick={actions.handleVerify}
              >
                {MODEL_SETTINGS_PAGE_COPY.verify}
              </Button>
              <Button
                className='model-settings-remove'
                color='danger'
                variant='text'
                disabled={model.isBusy || !model.hasStoredKey}
                onClick={actions.handleRemove}
              >
                {MODEL_SETTINGS_PAGE_COPY.remove}
              </Button>
            </View>
          </View>
        </>
      ) : null}
    </View>
  )
}
