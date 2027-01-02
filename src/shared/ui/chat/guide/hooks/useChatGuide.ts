import type { ChatGuideController, ChatGuideProps } from '../models/chat-guide.model'

export function useChatGuide({ guide, onStart }: ChatGuideProps): ChatGuideController {
  return {
    model: {
      guide,
    },
    actions: {
      handleStart: () => {
        onStart?.()
      },
    },
  }
}
