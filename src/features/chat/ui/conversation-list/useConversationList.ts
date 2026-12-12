import type { ConversationListActions, ConversationListProps } from './ConversationList.model'

export function useConversationList({
  onOpen,
  onManage,
}: ConversationListProps): ConversationListActions {
  return {
    handleOpen: (conversationId) => {
      onOpen(conversationId)
    },
    handleManage: (conversation) => {
      onManage(conversation)
    },
  }
}
