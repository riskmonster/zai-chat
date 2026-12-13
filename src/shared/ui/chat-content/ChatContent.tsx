import type { ReactElement } from 'react'

import { toChatContentModel, type ChatContentProps } from './models/chat-content.model'
import ChatContentView from './views/ChatContentView'

export function ChatContent(props: ChatContentProps): ReactElement {
  return <ChatContentView {...toChatContentModel(props)} />
}
