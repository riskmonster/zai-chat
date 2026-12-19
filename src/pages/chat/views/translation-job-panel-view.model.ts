import type { ChatTranslationJobPanelModel } from '../models/chat-translation-job.model'

interface TranslationJobPanelActionHandlers {
  onTogglePage: (pageNo: number) => void
  onDownload: () => void
  onDismiss: () => void
}

export interface TranslationJobPanelViewProps {
  model: ChatTranslationJobPanelModel
  actions: TranslationJobPanelActionHandlers
}
