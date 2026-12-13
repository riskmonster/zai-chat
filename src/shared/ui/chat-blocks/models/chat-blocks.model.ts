import type { ChatPanelBlock } from '../../chat-panel/models/chat-panel.model'

export interface ChatBlocksProps {
  blocks: readonly ChatPanelBlock[]
}

export interface ChatBlocksModel {
  blocks: readonly ChatPanelBlock[]
}

export function toChatBlocksModel(props: ChatBlocksProps): ChatBlocksModel {
  return { blocks: props.blocks }
}
