import type { ReactNode } from 'react'

import type { ChatFormOptionsResolver, ChatRenderers } from '../../models/chat-content.model'
import type { ChatMessage, ChatMessageView } from '../../models/chat-message.model'

export type ChatFormSubmitForMessage = (
  messageId: string,
  values: Record<string, string>,
) => void | Promise<void>

export interface ChatMessageItemViewProps {
  message: ChatMessageView
  thinkingPercent: number
  renderers?: ChatRenderers | undefined
  renderMessageExtra?: ((message: ChatMessage) => ReactNode) | undefined
  onFormSubmit?: ChatFormSubmitForMessage | undefined
  resolveFormOptions?: ChatFormOptionsResolver | undefined
  onLongPress: () => void
}
