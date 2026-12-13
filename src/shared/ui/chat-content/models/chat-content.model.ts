import type { ChatPanelRender } from '../../chat-panel/models/chat-panel.model'

export interface ChatContentProps {
  render: ChatPanelRender
}

export interface ChatContentModel {
  render: ChatPanelRender
}

export function toChatContentModel(props: ChatContentProps): ChatContentModel {
  return { render: props.render }
}
