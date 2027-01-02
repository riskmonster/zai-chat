import type { ReactElement } from 'react'

import { Button, Loading, ScrollView, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/cascader-field/index.scss'

import { CASCADER_FIELD_COPY, resolveCascaderLevelLabel } from '../models/cascader-field.model'
import type { CascaderFieldViewProps } from './cascader-field-view.model'

export default function CascaderFieldView({
  model,
  actions,
}: CascaderFieldViewProps): ReactElement {
  const rootClassName = [
    'cascader-field',
    model.isTriggerDisabled ? 'cascader-field--disabled' : '',
    model.variant === 'inline' ? 'cascader-field--inline' : '',
    model.className,
  ]
    .filter((part) => part.length > 0)
    .join(' ')
  const currentColumn = model.columns[model.columns.length - 1] ?? []
  const currentLevelIndex = model.columns.length - 1
  const selectedValue = model.activePath[currentLevelIndex]
  const renderOptionsContent = (): ReactElement => {
    if (model.isLoading) {
      return (
        <Loading className='cascader-field__loading'>{CASCADER_FIELD_COPY.loadingText}</Loading>
      )
    }
    if (currentColumn.length === 0) {
      return <Text className='cascader-field__empty'>{CASCADER_FIELD_COPY.emptyText}</Text>
    }
    return (
      <>
        {currentColumn.map((option) => (
          <View
            key={option.value}
            className={
              option.value === selectedValue
                ? 'cascader-field__option cascader-field__option--selected'
                : 'cascader-field__option'
            }
            onClick={() => {
              actions.handleOptionPress(currentLevelIndex, option)
            }}
          >
            <Text className='cascader-field__option-label'>{option.label}</Text>
            {option.description !== undefined && option.description.length > 0 ? (
              <Text className='cascader-field__option-desc'>{option.description}</Text>
            ) : null}
          </View>
        ))}
      </>
    )
  }

  return (
    <View className={rootClassName}>
      <View
        className='cascader-field__trigger'
        onClick={actions.handleTriggerPress}
      >
        <Text className='cascader-field__label'>{model.label}</Text>
        <Text
          className={
            model.displayText === model.placeholder
              ? 'cascader-field__value cascader-field__value--placeholder'
              : 'cascader-field__value'
          }
        >
          {model.displayText}
        </Text>
      </View>
      {model.isOpen ? (
        <View className='cascader-field__overlay'>
          <View
            className='cascader-field__mask'
            onClick={actions.handleDismiss}
          />
          <View className='cascader-field__sheet'>
            <View className='cascader-field__handle' />
            <View className='cascader-field__header'>
              <Text className='cascader-field__title'>{model.title}</Text>
              <Button
                className='cascader-field__close'
                size='mini'
                variant='text'
                onClick={actions.handleDismiss}
              >
                关闭
              </Button>
            </View>
            {model.activePath.length > 0 ? (
              <View className='cascader-field__tabs'>
                {model.activePath.map((_, levelIndex) => (
                  <Text
                    key={levelIndex}
                    className={
                      levelIndex === model.activePath.length - 1
                        ? 'cascader-field__tab cascader-field__tab--active'
                        : 'cascader-field__tab'
                    }
                    onClick={() => {
                      actions.handleTabPress(levelIndex)
                    }}
                  >
                    {resolveCascaderLevelLabel(model.levelLabels, levelIndex)}
                  </Text>
                ))}
              </View>
            ) : null}
            <ScrollView
              className='cascader-field__options'
              scrollY
            >
              {renderOptionsContent()}
            </ScrollView>
          </View>
        </View>
      ) : null}
    </View>
  )
}
