import { chatApi } from '@/shared/api/chat'

/**
 * 会话历史领域服务：薄路由层，清除当前用户全部会话。
 */
export async function clearChatHistory(): Promise<void> {
  await chatApi.clearConversations()
}
