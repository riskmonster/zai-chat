import type { ChatComposerProps } from '../composer/models/chat-composer.model'
import type { ChatMessageListPropsWithRender } from '../message-list/ChatMessageList'
import type { ChatProps } from '../models/chat.model'

export interface ChatController {
  listProps: ChatMessageListPropsWithRender
  composerProps: ChatComposerProps
  className: string
}

/** 组合根编排：把 ChatProps 拆分为消息列表区与输入栏区两组 props */
export function useChat(props: ChatProps): ChatController {
  const {
    messages,
    runState,
    isLoading,
    notice,
    listHeader,
    listFooter,
    emptyContent,
    composerNotice,
    isVoiceDisabled = false,
    renderers,
    onFormSubmit,
    resolveFormOptions,
    onVoiceSubmit,
    resolveMessageActions,
    renderMessageExtra,
    onSubmit,
    onStop,
    onMessageAction,
    placeholder,
    draftSeed,
    className = '',
  } = props

  return {
    listProps: {
      messages,
      runState,
      isLoading,
      notice,
      listHeader,
      listFooter,
      emptyContent,
      resolveMessageActions,
      renderMessageExtra,
      onMessageAction,
      renderers,
      onFormSubmit,
      resolveFormOptions,
    },
    composerProps: {
      runState,
      placeholder,
      draftSeed,
      composerNotice,
      isVoiceDisabled,
      onVoiceSubmit,
      onSubmit,
      onStop,
    },
    className,
  }
}
