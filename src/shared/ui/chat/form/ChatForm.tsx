import type { ReactElement } from 'react'

import { useChatForm } from './hooks/useChatForm'
import ChatFormView from './views/ChatFormView'
import type { ChatFormProps } from './models/chat-form.model'

export function ChatForm(props: ChatFormProps): ReactElement {
  const controller = useChatForm(props)
  return (
    <ChatFormView
      {...props}
      controller={controller}
    />
  )
}
