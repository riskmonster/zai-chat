import type { ReactElement } from 'react'

import { useChatGuide } from './hooks/useChatGuide'
import type { ChatGuideProps } from './models/chat-guide.model'
import ChatGuideView from './views/ChatGuideView'

export function ChatGuide(props: ChatGuideProps): ReactElement {
  const controller = useChatGuide(props)

  return <ChatGuideView {...controller} />
}
