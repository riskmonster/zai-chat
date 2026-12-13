import type { ReactElement } from 'react'

import '@/styles/package-chat/pages/chat/detail.scss'

import { useChatDetailPage } from '@/pages/chat/hooks/useChatDetailPage'
import ChatDetailView from '@/pages/chat/views/chat-detail-view'

export default function ChatDetailPage(): ReactElement {
  const controller = useChatDetailPage()

  return <ChatDetailView {...controller} />
}
