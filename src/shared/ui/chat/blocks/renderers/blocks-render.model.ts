import type { ChatRender, ChatRenderContext } from '../../models/chat-content.model'

export interface BlocksRenderProps {
  render: Extract<ChatRender, { kind: 'blocks' | 'doc' }>
  context?: ChatRenderContext | undefined
  isStreaming?: boolean | undefined
}
