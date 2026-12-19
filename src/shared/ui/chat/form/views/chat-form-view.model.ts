import type { ChatFormController } from '../hooks/useChatForm'
import type { ChatFormProps } from '../models/chat-form.model'

export interface ChatFormViewProps extends ChatFormProps {
  controller: ChatFormController
}
