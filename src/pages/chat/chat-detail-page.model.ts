import type { ChatDetailModel, ChatSkillId } from '@/features/chat/public'

interface ChatDetailPageModel extends ChatDetailModel {
  initialPrompt: string
  composerError: string | undefined
  scrollIntoView: string
  showJumpToLatest: boolean
}

export interface ChatDetailScrollEvent {
  detail: {
    scrollTop: number
  }
}

interface ChatDetailPageActions {
  reloadMessages: () => void
  retryGeneration: () => void
  sendText: (text: string, skillId?: ChatSkillId | null) => Promise<boolean>
  sendSuggestedText: (text: string) => void
  stopGeneration: () => void
  handleScroll: (event: ChatDetailScrollEvent) => void
  jumpToLatest: () => void
}

export interface ChatDetailPageController {
  model: ChatDetailPageModel
  actions: ChatDetailPageActions
}

export const CHAT_DETAIL_PAGE_COPY = {
  navigationTitle: '小翟 AI',
  reload: '重新加载',
  jumpToLatest: '回到最新',
} as const

export function normalizeRouteParam(value?: string): string {
  if (value === undefined || value.length === 0) {
    return ''
  }
  try {
    return decodeURIComponent(value)
  } catch {
    return value
  }
}
