import type { ReactElement } from 'react'

import '@/styles/pages/chat/detail.scss'

import { useChatDetailPage } from './hooks/useChatDetailPage'
import ChatDetailView from './views/chat-detail-view'

export default function ChatDetailPage(): ReactElement {
  const controller = useChatDetailPage()

  return <ChatDetailView {...controller} />
}
