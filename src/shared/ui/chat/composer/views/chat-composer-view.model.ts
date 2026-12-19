import type { ChatComposerActions, ChatComposerModel } from '../models/chat-composer.model'

export interface ChatComposerViewProps {
  model: ChatComposerModel
  actions: ChatComposerActions
}
