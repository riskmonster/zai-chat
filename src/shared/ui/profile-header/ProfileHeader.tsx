import type { ReactElement } from 'react'

import { useProfileHeader } from './hooks/useProfileHeader'
import type { ProfileHeaderProps } from './models/profile-header.model'
import ProfileHeaderView from './views/ProfileHeaderView'

export function ProfileHeader(props: ProfileHeaderProps): ReactElement {
  const controller = useProfileHeader(props)

  return <ProfileHeaderView {...controller} />
}
