import type { ReactElement } from 'react'

import { Button, Chat, Checkbox, Text, View, Wechat } from '@/shared/ui/shell'

import { LOGIN_PAGE_COPY } from './login-page.model'
import { useLogin } from './useLogin'
import './index.scss'

export default function LoginPage(): ReactElement {
  const { model, actions } = useLogin()

  return (
    <View className='login-page'>
      <View className='login-page__ambient login-page__ambient--top' />
      <View className='login-page__ambient login-page__ambient--bottom' />

      <View className='login-page__hero'>
        <View className='login-page__mark'>
          <Chat
            className='login-page__mark-icon'
            color='#ffffff'
            size={58}
          />
        </View>
        <Text className='login-page__brand'>{LOGIN_PAGE_COPY.brand}</Text>
        <Text className='login-page__title'>{LOGIN_PAGE_COPY.title}</Text>
        <Text className='login-page__description'>{LOGIN_PAGE_COPY.description}</Text>
      </View>

      <View className='login-page__panel'>
        <Checkbox
          className='login-page__privacy'
          checked={model.hasAcceptedPrivacy}
          shape='round'
          size={34}
          onChange={actions.togglePrivacy}
        >
          {LOGIN_PAGE_COPY.privacy}
        </Checkbox>
        {model.errorMessage.length > 0 ? (
          <View className='login-page__error'>
            <Text>{model.errorMessage}</Text>
          </View>
        ) : null}
        <Button
          block
          className='login-page__submit'
          color='primary'
          disabled={!model.canLogin}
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
