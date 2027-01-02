import type { ReactElement } from 'react'

import { Text, View } from '@/shared/ui/shell'

import '@/styles/package-mine/pages/me/privacy/index.scss'

import type { PrivacyViewProps } from './privacy-view.model'

export default function PrivacyView({ model }: PrivacyViewProps): ReactElement {
  return (
    <View className='privacy-page'>
      <Text className='privacy-page__title'>{model.title}</Text>
      <Text className='privacy-page__content'>{model.content}</Text>
    </View>
  )
}
