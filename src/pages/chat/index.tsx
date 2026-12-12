import type { ReactElement } from 'react'

import '@/styles/pages/chat/index.scss'

import { useChatListPage } from './hooks/useChatListPage'
import ChatListView from './views/chat-list-view'

export default function ChatListPage(): ReactElement {
  const controller = useChatListPage()

  return <ChatListView {...controller} />
}
