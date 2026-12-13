import type { ReactElement } from 'react'

import { toChatBlocksModel, type ChatBlocksProps } from './models/chat-blocks.model'
import ChatBlocksView from './views/ChatBlocksView'

export function ChatBlocks(props: ChatBlocksProps): ReactElement {
  return <ChatBlocksView {...toChatBlocksModel(props)} />
}
