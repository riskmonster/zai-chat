import type { ReactElement } from 'react'

import { useChatPanel } from './hooks/useChatPanel'
import type { ChatPanelProps } from './models/chat-panel.model'
import ChatPanelView from './views/ChatPanelView'

export function ChatPanel(props: ChatPanelProps): ReactElement {
  const controller = useChatPanel(props)

  return <ChatPanelView {...controller} />
}
