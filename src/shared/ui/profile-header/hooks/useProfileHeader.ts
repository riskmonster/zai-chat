import { useMemo } from 'react'

import type { ProfileHeaderController, ProfileHeaderProps } from '../models/profile-header.model'

export function useProfileHeader(props: ProfileHeaderProps): ProfileHeaderController {
  const {
    avatarUrl,
    avatarFallback,
    name,
    idLabel = '',
    showQrEntry: isQrEntryShown = false,
    onAvatarPress,
    onNamePress,
    onIdPress,
    onQrPress,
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
        showQrEntry: isQrEntryShown,
        hasAvatarPress: onAvatarPress !== undefined,
        hasNamePress: onNamePress !== undefined,
        hasIdPress: onIdPress !== undefined,
        hasQrPress: onQrPress !== undefined,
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
        handleQrPress: () => {
          onQrPress?.()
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
      isQrEntryShown,
      onAvatarPress,
      onNamePress,
      onIdPress,
      onQrPress,
      onHeaderPress,
      className,
    ],
  )
}
