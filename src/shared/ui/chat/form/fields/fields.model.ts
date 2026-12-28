import type {
  ChatCascadeLevel,
  ChatFormField,
  ChatFormOptionsResolver,
} from '../../models/chat-content.model'

/** cascade 字段的层级选项解析器：与 ChatRenderContext.resolveFormOptions 同签名 */
export type ChatCascadeOptionsResolver = ChatFormOptionsResolver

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

export interface ChatFormCascadeFieldControlProps extends ChatFormFieldControlProps {
  value: string
  onChange: (key: string, value: string) => void
  resolveOptions?: ChatCascadeOptionsResolver | undefined
}

/** cascade 层级 → 级联选项节点；静态 options 在前、动态结果去重追加 */
export function cascadeLevelOptions(
  level: ChatCascadeLevel | undefined,
  dynamicOptions: readonly string[],
): { value: string; label: string }[] {
  const merged = [...new Set([...(level?.options ?? []), ...dynamicOptions])]
  return merged.map((option) => ({ value: option, label: option }))
}
