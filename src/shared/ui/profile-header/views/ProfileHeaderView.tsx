import type { ReactElement } from 'react'

import { Avatar, Text, View } from '@/shared/ui/shell'

import '@/styles/shared/ui/profile-header/index.scss'

import type { ProfileHeaderViewProps } from './profile-header-view.model'

export default function ProfileHeaderView({
  model,
  actions,
}: ProfileHeaderViewProps): ReactElement {
  const headerClass = ['profile-header', model.className]
    .filter((part) => part.length > 0)
    .join(' ')

  return (
    <View
      className={headerClass}
      {...(model.hasHeaderPress ? { hoverClass: 'profile-header--pressed' } : {})}
      onClick={() => {
        actions.handleHeaderPress()
      }}
    >
      <View
        className={model.hasAvatarPress ? 'profile-header__pressable' : ''}
        {...(model.hasAvatarPress ? { hoverClass: 'profile-header__pressable--active' } : {})}
        onClick={(event) => {
          event.stopPropagation()
          actions.handleAvatarPress()
        }}
      >
        <Avatar
          className='profile-header__avatar'
          shape='circle'
          size='large'
          {...(model.avatarUrl !== undefined ? { src: model.avatarUrl } : {})}
        >
          {model.avatarFallback}
        </Avatar>
      </View>

      <View className='profile-header__copy'>
        <Text
          className={
            model.hasNamePress
              ? 'profile-header__name profile-header__name--pressable'
              : 'profile-header__name'
          }
          onClick={(event) => {
            event.stopPropagation()
            actions.handleNamePress()
          }}
        >
          {model.name}
        </Text>
        {model.idLabel.length > 0 ? (
          <Text
            className={
              model.hasIdPress
                ? 'profile-header__id profile-header__id--pressable'
                : 'profile-header__id'
            }
            onClick={(event) => {
              event.stopPropagation()
              actions.handleIdPress()
            }}
          >
            {model.idLabel}
          </Text>
        ) : null}
        {model.metaLabel.length > 0 ? (
          <Text className='profile-header__id'>{model.metaLabel}</Text>
        ) : null}
      </View>
    </View>
  )
}
