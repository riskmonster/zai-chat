import type { ReactElement } from 'react'

import { Button, Checkbox, Image, Text, View, Wechat } from '@/shared/ui/shell'

import appIcon from '@/assets/app-icon.png'

import { LOGIN_PAGE_COPY } from '../models/login-page.model'
import type { LoginViewProps } from './login-view.model'

export default function LoginView({ model, actions }: LoginViewProps): ReactElement {
  return (
    <View className='login-page'>
      <View className='login-page__ambient login-page__ambient--top' />
      <View className='login-page__ambient login-page__ambient--bottom' />

      <View className='login-page__hero'>
        <View className='login-page__mark'>
          <Image
            className='login-page__mark-icon'
            mode='aspectFill'
            src={appIcon}
          />
        </View>
        <Text className='login-page__brand'>{LOGIN_PAGE_COPY.brand}</Text>
        <Text className='login-page__title'>{LOGIN_PAGE_COPY.title}</Text>
        <Text className='login-page__description'>{LOGIN_PAGE_COPY.description}</Text>
      </View>

      <View className='login-page__panel'>
        <View className='login-page__privacy'>
          <Checkbox
            className='login-page__privacy-check'
            checked={model.hasAcceptedPrivacy}
            shape='round'
            size={34}
            onChange={actions.togglePrivacy}
          />
          <View className='login-page__privacy-body'>
            <Text
              className='login-page__privacy-text'
              onClick={actions.togglePrivacyAgreement}
            >
              {LOGIN_PAGE_COPY.privacyPrefix}
            </Text>
            <Text
              className='login-page__privacy-link'
              onClick={actions.openPrivacy}
            >
              {LOGIN_PAGE_COPY.privacyLink}
            </Text>
          </View>
        </View>
        {model.errorMessage.length > 0 ? (
          <View className='login-page__error'>
            <Text>{model.errorMessage}</Text>
          </View>
        ) : null}
        <Button
          block
          className='login-page__submit'
          color='primary'
          icon={
            <Wechat
              color='#ffffff'
              size={38}
            />
          }
          iconPosition='left'
          loading={model.isSubmitting}
          onClick={actions.login}
          shape='round'
          size='large'
        >
          {model.isSubmitting ? LOGIN_PAGE_COPY.submitting : LOGIN_PAGE_COPY.login}
        </Button>
        <Text className='login-page__footnote'>{LOGIN_PAGE_COPY.footnote}</Text>
      </View>
    </View>
  )
}
