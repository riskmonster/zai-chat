import type { ChatRender, ChatRenderContext } from '../../models/chat-content.model'

export interface MarkdownRenderProps {
  render: Extract<ChatRender, { kind: 'markdown' }>
  context?: ChatRenderContext | undefined
  isStreaming?: boolean | undefined
}
