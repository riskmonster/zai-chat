import type { ReactElement } from 'react'

import { useChat } from './hooks/useChat'
import type { ChatProps } from './models/chat.model'
import ChatView from './views/ChatView'

export function Chat(props: ChatProps): ReactElement {
  const controller = useChat(props)
  return (
    <ChatView
      className={controller.className}
      composerProps={controller.composerProps}
      entryContent={controller.entryContent}
      listProps={controller.listProps}
    />
  )
}
