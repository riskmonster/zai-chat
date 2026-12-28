import type { ReactElement } from 'react'

import { Steps as TaroSteps, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/steps/index.scss'

import type { StepsItem } from '../models/steps.model'
import type { StepsViewProps } from './steps-view.model'

function renderStepContent(item: StepsItem): ReactElement {
  return (
    <View className='steps__content'>
      <Text className='steps__title'>{item.title}</Text>
      {item.description !== undefined && item.description.length > 0 ? (
        <Text className='steps__desc'>{item.description}</Text>
      ) : null}
    </View>
  )
}

export default function StepsView({ model, actions }: StepsViewProps): ReactElement {
  return (
    <TaroSteps
      alternativeLabel={model.alternativeLabel}
      className={model.className}
      direction={model.direction}
      value={model.currentIndex}
    >
      {model.items.map((item, index) => (
        <TaroSteps.Step
          key={item.key}
          disabled={item.disabled ?? false}
          icon={item.icon}
          onClick={() => {
            actions.handleStepPress(index)
          }}
        >
          {renderStepContent(item)}
        </TaroSteps.Step>
      ))}
    </TaroSteps>
  )
}
