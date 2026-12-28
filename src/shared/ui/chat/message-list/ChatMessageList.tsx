import type { ReactElement } from 'react'

import type { ChatFormSubmitHandler } from '../models/chat-composer.model'
import type { ChatFormOptionsResolver, ChatRenderers } from '../models/chat-content.model'
import { useChatMessageList } from './hooks/useChatMessageList'
import type { ChatMessageListProps } from './models/chat-message-list.model'
import ChatMessageListView from './views/ChatMessageListView'

export interface ChatMessageListPropsWithRender extends ChatMessageListProps {
  renderers?: ChatRenderers | undefined
  onFormSubmit?: ChatFormSubmitHandler | undefined
  resolveFormOptions?: ChatFormOptionsResolver | undefined
}

export function ChatMessageList(props: ChatMessageListPropsWithRender): ReactElement {
  const controller = useChatMessageList(props)
  return (
    <ChatMessageListView
      {...controller}
      renderers={props.renderers}
      renderMessageExtra={props.renderMessageExtra}
      onFormSubmit={props.onFormSubmit}
      resolveFormOptions={props.resolveFormOptions}
    />
  )
}
