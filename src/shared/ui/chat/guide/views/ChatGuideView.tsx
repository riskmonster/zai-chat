import type { ReactElement } from 'react'

import { Button, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/chat/guide.scss'

import { CHAT_GUIDE_COPY } from '../models/chat-guide.model'

import type { ChatGuideViewProps } from './chat-guide-view.model'

export default function ChatGuideView({ model, actions }: ChatGuideViewProps): ReactElement {
  const { guide } = model
  return (
    <View className='chat-guide'>
      <View className='chat-guide__header'>
        {guide.title !== undefined && guide.title.length > 0 ? (
          <Text className='chat-guide__title'>{guide.title}</Text>
        ) : null}
        {guide.description !== undefined && guide.description.length > 0 ? (
          <Text className='chat-guide__description'>{guide.description}</Text>
        ) : null}
      </View>
      {guide.steps.length > 0 ? (
        <View className='chat-guide__steps'>
          {guide.steps.map((step, index) => (
            <View
              key={index}
              className='chat-guide__step'
            >
              <Text className='chat-guide__step-index'>{String(index + 1).padStart(2, '0')}</Text>
              <View className='chat-guide__step-body'>
                <Text className='chat-guide__step-title'>{step.title}</Text>
                {step.description !== undefined && step.description.length > 0 ? (
                  <Text className='chat-guide__step-description'>{step.description}</Text>
                ) : null}
              </View>
            </View>
          ))}
        </View>
      ) : null}
      <Button
        className='chat-guide__cta'
        onClick={actions.handleStart}
      >
        {guide.ctaLabel !== undefined && guide.ctaLabel.length > 0
          ? guide.ctaLabel
          : CHAT_GUIDE_COPY.defaultCtaLabel}
      </Button>
    </View>
  )
}
