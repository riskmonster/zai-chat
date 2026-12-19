import type { ChatRender, ChatRenderContext } from '../../models/chat-content.model'

export interface FormRenderProps {
  render: Extract<ChatRender, { kind: 'form' }>
  context?: ChatRenderContext | undefined
}
