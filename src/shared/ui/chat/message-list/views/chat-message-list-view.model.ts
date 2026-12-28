import type { ReactNode } from 'react'

import type { ChatFormSubmitHandler } from '../../models/chat-composer.model'
import type { ChatFormOptionsResolver, ChatRenderers } from '../../models/chat-content.model'
import type { ChatMessage } from '../../models/chat-message.model'
import type {
  ChatMessageListActions,
  ChatMessageListModel,
} from '../models/chat-message-list.model'

export interface ChatMessageListViewProps {
  model: ChatMessageListModel
  actions: ChatMessageListActions
  renderers?: ChatRenderers | undefined
  renderMessageExtra?: ((message: ChatMessage) => ReactNode) | undefined
  onFormSubmit?: ChatFormSubmitHandler | undefined
  resolveFormOptions?: ChatFormOptionsResolver | undefined
}
