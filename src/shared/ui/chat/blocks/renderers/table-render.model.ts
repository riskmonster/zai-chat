import type { ChatRender, ChatRenderContext } from '../../models/chat-content.model'

export interface TableRenderProps {
  render: Extract<ChatRender, { kind: 'table' }>
  context?: ChatRenderContext | undefined
}
