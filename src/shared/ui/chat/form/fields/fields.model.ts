import type { ChatFormField } from '../../models/chat-content.model'

/** 单字段控件契约：值/错误/禁用由 ChatForm 统一注入 */
export interface ChatFormFieldControlProps {
  field: ChatFormField
  value: string
  error: string
  disabled: boolean
  onChange: (key: string, value: string) => void
}
