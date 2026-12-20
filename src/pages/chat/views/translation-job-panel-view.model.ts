import type { ChatTranslationJobPanelModel } from '../models/chat-translation-job.model'

interface TranslationJobPanelActionHandlers {
  onTogglePage: (pageNo: number) => void
  onDownload: () => void
  /** 消息内卡片复用时无关闭入口；底部面板传入时展示「关闭」 */
  onDismiss?: (() => void) | undefined
  /** 任务未到终态时展示「取消任务」 */
  onCancel?: (() => void) | undefined
}

export interface TranslationJobPanelViewProps {
  model: ChatTranslationJobPanelModel
  actions: TranslationJobPanelActionHandlers
}
