import type { ChatFormField } from '../../models/chat-content.model'

/** 单字段控件契约：值/错误/禁用由 ChatForm 统一注入 */
export interface ChatFormFieldControlProps {
  field: ChatFormField
  error: string
  disabled: boolean
  isFocused: boolean
}

export interface ChatFormSelectFieldControlProps extends ChatFormFieldControlProps {
  value: string
  onChange: (key: string, value: string) => void
  isExpanded: boolean
  onToggleExpand: () => void
}
