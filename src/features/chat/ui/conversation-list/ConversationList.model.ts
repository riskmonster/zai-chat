import type { ConversationView } from '../../model/chat-view-model'

export interface ConversationListProps {
  conversations: ConversationView[]
  onOpen: (conversationId: string) => void
  onManage: (conversation: ConversationView) => void
}

export interface ConversationListActions {
  handleOpen: (conversationId: string) => void
  handleManage: (conversation: ConversationView) => void
}
