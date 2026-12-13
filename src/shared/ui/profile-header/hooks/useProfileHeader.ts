import { useMemo } from 'react'

import type { ProfileHeaderController, ProfileHeaderProps } from '../models/profile-header.model'

export function useProfileHeader(props: ProfileHeaderProps): ProfileHeaderController {
  const {
    avatarUrl,
    avatarFallback,
    name,
    idLabel = '',
    metaLabel = '',
    onAvatarPress,
    onNamePress,
    onIdPress,
    onHeaderPress,
    className = '',
  } = props

  return useMemo<ProfileHeaderController>(
    () => ({
      model: {
        avatarUrl,
        avatarFallback,
        name,
        idLabel,
        metaLabel,
        hasAvatarPress: onAvatarPress !== undefined,
        hasNamePress: onNamePress !== undefined,
        hasIdPress: onIdPress !== undefined,
        hasHeaderPress: onHeaderPress !== undefined,
        className,
      },
      actions: {
        handleAvatarPress: () => {
          onAvatarPress?.()
        },
        handleNamePress: () => {
          onNamePress?.()
        },
        handleIdPress: () => {
          onIdPress?.()
        },
        handleHeaderPress: () => {
          onHeaderPress?.()
        },
      },
    }),
    [
      avatarUrl,
      avatarFallback,
      name,
      idLabel,
      metaLabel,
      onAvatarPress,
      onNamePress,
      onIdPress,
      onHeaderPress,
      className,
    ],
  )
}
