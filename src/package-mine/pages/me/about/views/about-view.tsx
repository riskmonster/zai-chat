import type { ReactElement } from 'react'

import { Button, Empty, Loading, Text, View } from '@/shared/ui/shell'

import { ABOUT_PAGE_COPY } from '../models/about-page.model'
import type { AboutViewProps } from './about-view.model'

export default function AboutView({ model, actions }: AboutViewProps): ReactElement {
  if (model.status === 'loading') {
    return (
      <View className='about-page'>
        <Loading className='about-page__loading' />
      </View>
    )
  }

  if (model.status === 'error') {
    return (
      <View className='about-page'>
        <Empty className='about-page__empty'>
          <Empty.Description>{model.errorMessage}</Empty.Description>
        </Empty>
        <Button
          className='about-page__retry'
          onClick={actions.retry}
        >
          {ABOUT_PAGE_COPY.retry}
        </Button>
      </View>
    )
  }

  return (
    <View className='about-page'>
      <View className='about-page__hero'>
        <Text className='about-page__title'>{model.title}</Text>
        <Text className='about-page__desc'>{model.description}</Text>
        {model.version.length > 0 ? (
          <Text className='about-page__version'>{model.version}</Text>
        ) : null}
      </View>
      <Text className='about-page__content'>{model.content}</Text>
      <Button
        className='about-page__cta'
        onClick={actions.openAssistantChat}
      >
        {ABOUT_PAGE_COPY.chatCta}
      </Button>
      <Text className='about-page__note'>{model.versionNote}</Text>
    </View>
  )
}
