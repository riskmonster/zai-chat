import type { ReactElement } from 'react'

import { useChatEntryGuide } from './hooks/useChatEntryGuide'
import type { ChatEntryGuideProps } from './models/chat-entry-guide.model'
import ChatEntryGuideView from './views/ChatEntryGuideView'

export function ChatEntryGuide(props: ChatEntryGuideProps): ReactElement {
  const controller = useChatEntryGuide(props)
  return <ChatEntryGuideView {...controller} />
}
