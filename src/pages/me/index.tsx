import type { ReactElement } from 'react'

import {
  Avatar,
  Button,
  Cell,
  CellGroup,
  Chat,
  Dialog,
  Edit,
  InfoOutlined,
  SettingOutlined,
  Text,
  View,
} from '@/shared/ui/shell'

import { ME_PAGE_COPY } from './me-page.model'
import { useMePage } from './useMePage'

import './index.scss'

export default function MePage(): ReactElement {
  const { model, actions } = useMePage()

  return (
    <View className='me-page'>
      <View className='me-page__ambient' />

      <View className='me-profile'>
        <Avatar
          className='me-avatar'
          shape='circle'
          size='large'
          {...(model.avatarUrl !== undefined ? { src: model.avatarUrl } : {})}
        >
          {model.avatarFallback}
        </Avatar>
        <View className='me-profile__copy'>
          <Text className='me-name'>{model.displayName}</Text>
          <Text className='me-caption'>{ME_PAGE_COPY.connected}</Text>
        </View>
      </View>

      <View className='me-section'>
        <Text className='me-section__title'>{ME_PAGE_COPY.dataSection}</Text>
        <CellGroup
          className='me-cell-group'
          bordered={false}
          inset
        >
          <Cell
            brief={ME_PAGE_COPY.dataDescription}
            briefClass='me-cell__brief'
            className='me-cell'
            icon={
              <View className='me-cell__icon'>
                <Chat
                  color='#087f68'
                  size={32}
                />
              </View>
            }
            size='large'
            title={ME_PAGE_COPY.dataTitle}
            titleClass='me-cell__title'
          />
        </CellGroup>
      </View>

      <View className='me-section'>
        <Text className='me-section__title'>{ME_PAGE_COPY.appSection}</Text>
        <CellGroup
          className='me-cell-group'
          bordered={false}
          inset
        >
          <Cell
            brief={ME_PAGE_COPY.modelSettingsBrief}
            briefClass='me-cell__brief'
            className='me-cell'
            clickable
            icon={
              <View className='me-cell__icon'>
                <Edit
                  color='#087f68'
                  size={32}
                />
              </View>
            }
            isLink
            onClick={actions.openModelSettings}
            size='large'
            title={ME_PAGE_COPY.modelSettings}
            titleClass='me-cell__title'
          />
          <Cell
            className='me-cell'
            clickable
            icon={
              <View className='me-cell__icon'>
                <InfoOutlined
                  color='#087f68'
                  size={32}
                />
              </View>
            }
            isLink
            onClick={actions.openPrivacy}
            size='large'
            title={ME_PAGE_COPY.privacy}
            titleClass='me-cell__title'
          />
          <Cell
            className='me-cell'
            clickable
            extra={ME_PAGE_COPY.version}
            icon={
              <View className='me-cell__icon'>
                <SettingOutlined
                  color='#087f68'
                  size={32}
                />
              </View>
            }
            isLink
            onClick={actions.openAbout}
            size='large'
            title={ME_PAGE_COPY.about}
            titleClass='me-cell__title'
            valueClass='me-cell__value'
          />
        </CellGroup>
      </View>

      <Button
        block
        className='me-logout'
        color='danger'
        disabled={model.isLoggingOut}
        loading={model.isLoggingOut}
        onClick={actions.openLogoutDialog}
        variant='text'
      >
        {ME_PAGE_COPY.logout}
      </Button>

      <Text className='me-version'>{ME_PAGE_COPY.versionNote}</Text>

      <Dialog
        cancel={ME_PAGE_COPY.cancel}
        confirm={ME_PAGE_COPY.confirm}
        message={ME_PAGE_COPY.logoutDialogMessage}
        open={model.isLogoutDialogOpen}
        title={ME_PAGE_COPY.logoutDialogTitle}
        onCancel={actions.closeLogoutDialog}
        onConfirm={actions.confirmLogout}
      />
    </View>
  )
}
