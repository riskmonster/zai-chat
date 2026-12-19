import type { ChatComposerProps } from '../composer/models/chat-composer.model'
import type { ChatMessageListPropsWithRender } from '../message-list/ChatMessageList'

export interface ChatViewProps {
  listProps: ChatMessageListPropsWithRender
  composerProps: ChatComposerProps
  className?: string | undefined
}
