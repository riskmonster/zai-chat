import type {
  ChatCatalogDiscipline,
  ChatCatalogItemSelection,
  ChatCatalogLangGroup,
  ChatGreeting,
} from '../models/chat-entry-guide.model'

export interface ChatEntryGuideModel {
  greeting: ChatGreeting | undefined
  catalog: readonly ChatCatalogDiscipline[] | undefined
  /** catalog 按语言重排后的分组；undefined 表示 catalog 未就绪 */
  catalogGroups: readonly ChatCatalogLangGroup[] | undefined
  expandedDisciplines: Record<string, boolean>
}

export interface ChatEntryGuideActions {
  toggleDiscipline: (key: string) => void
  pressStep: (prompt: string) => void
  pressCatalogItem: (selection: ChatCatalogItemSelection) => void
}

export interface ChatEntryGuideController {
  model: ChatEntryGuideModel
  actions: ChatEntryGuideActions
}

export type ChatEntryGuideViewProps = ChatEntryGuideController
