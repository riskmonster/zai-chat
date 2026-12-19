import type { ReactElement } from 'react'

import { useChatComposer } from './hooks/useChatComposer'
import type { ChatComposerProps } from './models/chat-composer.model'
import ChatComposerView from './views/ChatComposerView'

export function ChatComposer(props: ChatComposerProps): ReactElement {
  const controller = useChatComposer(props)
  return <ChatComposerView {...controller} />
}
