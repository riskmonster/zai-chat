import type { ChatRenderers } from '../../models/chat-content.model'
import type { ChatFormSubmitHandler } from '../../models/chat-composer.model'
import type {
  ChatMessageListActions,
  ChatMessageListModel,
} from '../models/chat-message-list.model'

export interface ChatMessageListViewProps {
  model: ChatMessageListModel
  actions: ChatMessageListActions
  renderers?: ChatRenderers | undefined
  onFormSubmit?: ChatFormSubmitHandler | undefined
}
