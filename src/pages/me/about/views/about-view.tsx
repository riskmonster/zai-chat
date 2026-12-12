import type { ReactElement } from 'react'

import { Text, View } from '@/shared/ui/shell'

import type { AboutViewProps } from './about-view.model'

export default function AboutView({ model }: AboutViewProps): ReactElement {
  return (
    <View className='about-page'>
      <View className='about-page__hero'>
        <Text className='about-page__title'>{model.title}</Text>
        <Text className='about-page__desc'>{model.description}</Text>
        <Text className='about-page__version'>{model.version}</Text>
      </View>
      <Text className='about-page__note'>{model.versionNote}</Text>
    </View>
  )
}
