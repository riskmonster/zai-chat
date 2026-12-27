import type { ChatCatalogDiscipline, ChatGreeting } from '../models/chat-entry-guide.model'

export interface ChatEntryGuideModel {
  greeting: ChatGreeting | undefined
  catalog: readonly ChatCatalogDiscipline[] | undefined
  expandedDisciplines: Record<string, boolean>
}

export interface ChatEntryGuideActions {
  toggleDiscipline: (name: string) => void
  pressStep: (prompt: string) => void
}

export interface ChatEntryGuideController {
  model: ChatEntryGuideModel
  actions: ChatEntryGuideActions
}

export type ChatEntryGuideViewProps = ChatEntryGuideController
