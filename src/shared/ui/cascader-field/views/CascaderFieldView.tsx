import type { ReactElement, ReactNode } from 'react'

import { Cascader, Cell, Popup, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/cascader-field/index.scss'

import type { CascaderFieldViewProps } from './cascader-field-view.model'

interface CascaderRenderOptionProps {
  option: {
    label?: ReactNode
    description?: unknown
  }
}

function renderCascaderOption({ option }: CascaderRenderOptionProps): ReactElement {
  const description = typeof option.description === 'string' ? option.description : ''
  return (
    <View className='cascader-field__option'>
      <Text className='cascader-field__option-label'>{option.label}</Text>
      {description.length > 0 ? (
        <Text className='cascader-field__option-desc'>{description}</Text>
      ) : null}
    </View>
  )
}

export default function CascaderFieldView({
  model,
  actions,
}: CascaderFieldViewProps): ReactElement {
  const rootClassName = [
    'cascader-field',
    model.isTriggerDisabled ? 'cascader-field--disabled' : '',
    model.className,
  ]
    .filter((part) => part.length > 0)
    .join(' ')

  return (
    <View className={rootClassName}>
      <Cell
        className='cascader-field__trigger'
        clickable={!model.isTriggerDisabled}
        extra={
          <Text
            className={
              model.displayText === model.placeholder
                ? 'cascader-field__value cascader-field__value--placeholder'
                : 'cascader-field__value'
            }
          >
            {model.displayText}
          </Text>
        }
        isLink={!model.isTriggerDisabled}
        onClick={actions.handleTriggerPress}
        size='large'
        title={model.label}
        titleClass='cascader-field__label'
      />
      <Popup
        open={model.isOpen}
        placement='bottom'
        rounded
        onClose={actions.handleDismiss}
      >
        <Cascader
          closeable
          options={model.cascaderOptions}
          placeholder={model.placeholder}
          title={model.title}
          value={[...model.activePath]}
          {...(model.loadData !== undefined ? { loadData: model.loadData } : {})}
          onChange={actions.handleChange}
          onClose={actions.handleDismiss}
          onSelect={actions.handleSelect}
          renderOption={renderCascaderOption}
        />
      </Popup>
    </View>
  )
}
