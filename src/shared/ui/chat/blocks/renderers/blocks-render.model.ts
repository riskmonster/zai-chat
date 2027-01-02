import type { ChatRender, ChatRenderContext } from '../../models/chat-content.model'

export interface BlocksRenderProps {
  render: Extract<ChatRender, { kind: 'blocks' }>
  context?: ChatRenderContext | undefined
  isStreaming?: boolean | undefined
}
