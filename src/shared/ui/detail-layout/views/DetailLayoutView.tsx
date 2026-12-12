import type { ReactElement } from 'react'

import { Button, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/detail-layout/index.scss'

import type { DetailLayoutViewProps } from './detail-layout-view.model'

export default function DetailLayoutView({ model, actions }: DetailLayoutViewProps): ReactElement {
  const className = ['detail-layout', model.className].filter((part) => part.length > 0).join(' ')

  return (
    <View className={className}>
      <View className='detail-layout__body'>
        <View className='detail-layout__card detail-layout__card--header'>
          {model.hasMark ? (
            <View className={`detail-layout__mark detail-layout__mark--${model.tone}`}>
              {model.icon ?? <Text className='detail-layout__mark-text'>{model.mark}</Text>}
            </View>
          ) : null}
          <View className='detail-layout__heading'>
            <Text className='detail-layout__title'>{model.title}</Text>
            {model.hasSummary ? (
              <Text className='detail-layout__summary'>{model.summary}</Text>
            ) : null}
          </View>
        </View>

        {model.showDescriptionCard ? (
          <View className='detail-layout__card detail-layout__card--body'>
            <Text className='detail-layout__desc'>{model.description}</Text>
          </View>
        ) : null}
        {model.hasBody && !model.showDescriptionCard ? model.children : null}
      </View>

      <View className='detail-layout__footer'>
        <Button
          block
          className='detail-layout__action'
          color='primary'
          disabled={model.isActionDisabled}
          loading={model.isActionLoading}
          onClick={actions.handleAction}
        >
          {model.actionLabel}
        </Button>
      </View>
    </View>
  )
}
