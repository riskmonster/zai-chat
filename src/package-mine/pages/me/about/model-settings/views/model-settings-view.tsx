import type { ReactElement } from 'react'

import {
  ActionSheet,
  Button,
  Cell,
  CellGroup,
  Checkbox,
  Field,
  Input,
  Loading,
  Text,
  View,
} from '@/shared/ui/shell'

import { MODEL_SETTINGS_PAGE_COPY } from '../models/model-settings-page.model'
import type { ModelSettingsViewProps } from './model-settings-view.model'

export default function ModelSettingsView({
  model,
  actions,
}: ModelSettingsViewProps): ReactElement {
  const providerActions = model.providers.map((provider) => ({
    name: provider.name,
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
          {!model.hasConfig ? (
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
            <Cell
              title={MODEL_SETTINGS_PAGE_COPY.providerLabel}
              extra={model.providerName}
              isLink
              onClick={actions.handleProviderSheetOpen}
            />
            {model.canUseManagedKey ? (
              <Cell
                title={MODEL_SETTINGS_PAGE_COPY.managedKeyLabel}
                brief={MODEL_SETTINGS_PAGE_COPY.managedKeyHint}
                extra={
                  <Checkbox
                    checked={model.draft.useManagedKey}
                    shape='round'
                    onChange={actions.handleManagedKeyToggle}
                  />
                }
              />
            ) : null}
            {model.draft.useManagedKey && model.canUseManagedKey ? null : (
              <Field label={MODEL_SETTINGS_PAGE_COPY.apiKeyLabel}>
                <Input
                  password
                  placeholder={
                    model.hasConfig && model.keyHint.length > 0
                      ? MODEL_SETTINGS_PAGE_COPY.apiKeyConfiguredHint(model.keyHint)
                      : MODEL_SETTINGS_PAGE_COPY.apiKeyPlaceholder
                  }
                  value={model.draft.apiKey}
                  onInput={(event) => {
                    actions.handleApiKeyInput(event.detail.value)
                  }}
                />
              </Field>
            )}
          </CellGroup>

          <ActionSheet
            actions={[...providerActions]}
            cancelText={MODEL_SETTINGS_PAGE_COPY.cancel}
            open={model.isProviderSheetOpen}
            safeArea='bottom'
            onClose={actions.handleProviderSheetClose}
            onSelect={(action) => {
              if (typeof action.value === 'string' && action.value.length > 0) {
                actions.handleProviderSelect(action.value)
              }
            }}
          />

          {model.errorMessage !== null && model.errorMessage.length > 0 ? (
            <Text className='model-settings-form-error'>{model.errorMessage}</Text>
          ) : null}

          <View className='model-settings-actions'>
            <View className='model-settings-actions-row'>
              <Button
                className='model-settings-test'
                variant='outlined'
                disabled={!model.canTest}
                loading={model.busyAction === 'test'}
                onClick={actions.handleTest}
              >
                {MODEL_SETTINGS_PAGE_COPY.test}
              </Button>
              <Button
                className='model-settings-connect'
                color={model.isLinked ? 'success' : 'default'}
                disabled={!model.canConnect}
                loading={model.busyAction === 'connect'}
                onClick={actions.handleConnect}
              >
                {MODEL_SETTINGS_PAGE_COPY.connect}
              </Button>
            </View>
            <Button
              className='model-settings-remove'
              variant='text'
              size='small'
              color='danger'
              disabled={model.isBusy || !model.hasConfig}
              onClick={actions.handleRemove}
            >
              {MODEL_SETTINGS_PAGE_COPY.remove}
            </Button>
          </View>
        </>
      ) : null}
    </View>
  )
}
