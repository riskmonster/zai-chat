import type { ReactElement, ReactNode } from 'react'

import {
  Avatar,
  Button,
  CellGroup,
  DeleteOutlined,
  Dialog,
  InfoOutlined,
  Input,
  MenuCell,
  Photograph,
  Popup,
  ShieldOutlined,
  Text,
  View,
} from '@/shared/ui/shell'

import {
  ME_CLEAR_HISTORY_COPY,
  ME_FOOTER_COPY,
  ME_LOGOUT_COPY,
  ME_PROFILE_COPY,
  ME_PROFILE_EDIT_COPY,
  type MeMenuIconKey,
} from '../models/me-page.model'
import type { MeViewProps } from './me-view.model'

const MENU_ICONS: Record<MeMenuIconKey, ReactNode> = {
  info: <InfoOutlined size={30} />,
  clear: <DeleteOutlined size={30} />,
  privacy: <ShieldOutlined size={30} />,
}

export default function MeView({ model, actions }: MeViewProps): ReactElement {
  const profileAvatarUrl =
    model.profileDraftAvatarUrl.length > 0 ? model.profileDraftAvatarUrl : model.avatarUrl

  return (
    <View className='me-page'>
      <View className='me-hero'>
        <Avatar
          className='me-hero__avatar'
          shape='circle'
          size='large'
          {...(model.avatarUrl !== undefined && model.avatarUrl.length > 0
            ? { src: model.avatarUrl }
            : {})}
        >
          {model.avatarFallback}
        </Avatar>
        <View className='me-hero__info'>
          <Text
            className='me-hero__name me-hero__name--pressable'
            onClick={actions.copyUserId}
          >
            {model.displayName}
          </Text>
          {model.idLabel.length > 0 ? (
            <Text
              className='me-hero__id me-hero__id--pressable'
              onClick={actions.copyUserId}
            >
              {model.idLabel}
            </Text>
          ) : null}
          {model.metaLabel.length > 0 ? (
            <Text className='me-hero__meta'>{model.metaLabel}</Text>
          ) : null}
        </View>
        <Button
          className='me-hero__edit'
          size='small'
          variant='outlined'
          onClick={actions.openProfileEdit}
        >
          {ME_PROFILE_COPY.editProfile}
        </Button>
      </View>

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
                {...(item.url !== undefined ? { url: item.url } : {})}
                {...(item.action === 'clearHistory'
                  ? { onPress: actions.openClearHistoryDialog }
                  : {})}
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

      <Popup
        className='me-profile-edit'
        closeable
        onClose={actions.closeProfileEdit}
        open={model.isProfileEditOpen}
        placement='bottom'
        rounded
      >
        <View className='me-profile-edit__panel'>
          <Text className='me-profile-edit__title'>{ME_PROFILE_EDIT_COPY.title}</Text>

          <View className='me-profile-edit__avatar-row'>
            <Avatar
              className='me-profile-edit__avatar'
              shape='circle'
              size='large'
              {...(profileAvatarUrl !== undefined && profileAvatarUrl.length > 0
                ? { src: profileAvatarUrl }
                : {})}
            >
              {model.avatarFallback}
            </Avatar>
            <Button
              className='me-profile-edit__avatar-button'
              icon={<Photograph size={28} />}
              onChooseAvatar={(event) => {
                const detail = event.detail as { avatarUrl?: unknown }
                if (typeof detail.avatarUrl === 'string' && detail.avatarUrl.length > 0) {
                  actions.chooseProfileAvatar(detail.avatarUrl)
                }
              }}
              openType='chooseAvatar'
              size='small'
              variant='outlined'
            >
              {ME_PROFILE_EDIT_COPY.chooseAvatar}
            </Button>
          </View>
          <Text className='me-profile-edit__avatar-label'>{ME_PROFILE_EDIT_COPY.avatarLabel}</Text>

          <Text className='me-profile-edit__label'>{ME_PROFILE_EDIT_COPY.nicknameLabel}</Text>
          <Input
            className='me-profile-edit__input'
            maxlength={64}
            onInput={(event) => {
              actions.changeProfileNickname(event.detail.value)
            }}
            placeholder={ME_PROFILE_EDIT_COPY.nicknamePlaceholder}
            type='nickname'
            value={model.profileDraftNickname}
          />

          {model.profileEditError.length > 0 ? (
            <Text className='me-profile-edit__error'>{model.profileEditError}</Text>
          ) : null}

          <View className='me-profile-edit__actions'>
            <Button
              disabled={model.isSavingProfile}
              onClick={actions.closeProfileEdit}
              variant='outlined'
            >
              {ME_PROFILE_EDIT_COPY.cancel}
            </Button>
            <Button
              disabled={model.isSavingProfile}
              loading={model.isSavingProfile}
              onClick={actions.saveProfile}
            >
              {ME_PROFILE_EDIT_COPY.save}
            </Button>
          </View>
        </View>
      </Popup>

      <Dialog
        cancel={ME_LOGOUT_COPY.cancel}
        confirm={ME_LOGOUT_COPY.confirm}
        message={ME_LOGOUT_COPY.dialogMessage}
        open={model.isLogoutDialogOpen}
        title={ME_LOGOUT_COPY.dialogTitle}
        onCancel={actions.closeLogoutDialog}
        onConfirm={actions.confirmLogout}
      />

      <Dialog
        cancel={ME_CLEAR_HISTORY_COPY.cancel}
        confirm={ME_CLEAR_HISTORY_COPY.confirm}
        message={ME_CLEAR_HISTORY_COPY.dialogMessage}
        open={model.isClearHistoryDialogOpen}
        title={ME_CLEAR_HISTORY_COPY.dialogTitle}
        onCancel={actions.closeClearHistoryDialog}
        onConfirm={actions.confirmClearHistory}
      />
    </View>
  )
}
