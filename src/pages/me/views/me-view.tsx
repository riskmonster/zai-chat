import type { ReactElement, ReactNode } from 'react'

import {
  Button,
  CellGroup,
  Dialog,
  InfoOutlined,
  MenuCell,
  ProfileHeader,
  SettingOutlined,
  Text,
  View,
} from '@/shared/ui/shell'

import { ME_FOOTER_COPY, ME_LOGOUT_COPY, type MeMenuIconKey } from '../models/me-page.model'
import type { MeViewProps } from './me-view.model'

const MENU_ICONS: Record<MeMenuIconKey, ReactNode> = {
  info: <InfoOutlined size={30} />,
  settings: <SettingOutlined size={30} />,
}

export default function MeView({ model, actions }: MeViewProps): ReactElement {
  return (
    <View className='me-page'>
      <ProfileHeader
        avatarFallback={model.avatarFallback}
        className='me-profile'
        idLabel={model.idLabel}
        name={model.displayName}
        showQrEntry
        {...(model.avatarUrl !== undefined ? { avatarUrl: model.avatarUrl } : {})}
        onAvatarPress={actions.openProfileSoon}
        onHeaderPress={actions.openProfileSoon}
        onIdPress={actions.copyUserId}
        onNamePress={actions.openProfileSoon}
        onQrPress={actions.openQrSoon}
      />

      {model.groups.map((group) => (
        <View
          key={group.id}
          className='me-group'
        >
          <CellGroup
            className='me-cell-group'
            inset
          >
            {group.items.map((item) => (
              <MenuCell
                key={item.id}
                className='me-cell'
                icon={
                  <View className={`me-cell__icon me-cell__icon--${item.tone}`}>
                    {MENU_ICONS[item.iconKey]}
                  </View>
                }
                label={item.label}
                url={item.url}
              />
            ))}
          </CellGroup>
        </View>
      ))}

      <Button
        className='me-logout'
        color='danger'
        disabled={model.isLoggingOut}
        loading={model.isLoggingOut}
        onClick={actions.openLogoutDialog}
        variant='text'
      >
        {ME_LOGOUT_COPY.logout}
      </Button>

      <Text className='me-version'>{ME_FOOTER_COPY.versionNote}</Text>

      <Dialog
        cancel={ME_LOGOUT_COPY.cancel}
        confirm={ME_LOGOUT_COPY.confirm}
        message={ME_LOGOUT_COPY.dialogMessage}
        open={model.isLogoutDialogOpen}
        title={ME_LOGOUT_COPY.dialogTitle}
        onCancel={actions.closeLogoutDialog}
        onConfirm={actions.confirmLogout}
      />
    </View>
  )
}
