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
    listFooter,
    emptyContent,
    contextBar,
    composerNotice,
    disclaimer,
    toolActions,
    toolsPanel,
    attachments,
    renderers,
    onFormSubmit,
    onVoiceSubmit,
    onRemoveAttachment,
    resolveMessageActions,
    onSubmit,
    onStop,
    onToolAction,
    onMessageAction,
    placeholder,
    initialDraft,
    className = '',
  } = props

  return {
    listProps: {
      messages,
      runState,
      isLoading,
      notice,
      listFooter,
      emptyContent,
      resolveMessageActions,
      onMessageAction,
      renderers,
      onFormSubmit,
    },
    composerProps: {
      runState,
      placeholder,
      initialDraft,
      contextBar,
      composerNotice,
      disclaimer,
      toolActions,
      toolsPanel,
      attachments,
      onVoiceSubmit,
      onRemoveAttachment,
      onSubmit,
      onStop,
      onToolAction,
    },
    className,
  }
}
