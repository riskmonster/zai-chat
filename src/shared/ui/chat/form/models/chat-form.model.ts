import type { ChatFormField } from '../../models/chat-content.model'
import type { ChatCascadeOptionsResolver } from '../fields/fields.model'

export interface ChatFormSchema {
  title?: string | undefined
  submitLabel?: string | undefined
  fields: readonly ChatFormField[]
}

export type ChatFormValues = Record<string, string>
export type ChatFormErrors = Record<string, string>
export type ChatFormSelectPresentation = 'chips' | 'grid' | 'picker'

export interface ChatFormProps {
  /** 后端下发的表单 schema */
  form: ChatFormSchema
  /** 校验通过后的提交回调；values 为字段 key → 字符串值（cascade 字段为 JSON 路径） */
  onSubmit: (values: ChatFormValues) => void | Promise<void>
  /** cascade 字段懒解析选项；缺省时仅渲染各级静态 options */
  resolveFormOptions?: ChatCascadeOptionsResolver | undefined
  /** 外部禁用（如生成中） */
  disabled?: boolean | undefined
}

export const CHAT_FORM_COPY = {
  defaultTitle: '请补充信息',
  submitLabel: '提交',
  requiredHint: '* 为必填',
  requiredError: '该项为必填',
  selectPlaceholder: '请选择',
} as const

export function resolveChatSelectPresentation(
  options: readonly string[] | undefined,
): ChatFormSelectPresentation {
  const optionCount = options?.length ?? 0
  if (optionCount <= 4) {
    return 'chips'
  }
  if (optionCount <= 12) {
    return 'grid'
  }
  return 'picker'
}

/** 必填校验：返回 key → 错误文案；无错误返回空对象 */
export function validateChatForm(
  fields: readonly ChatFormField[],
  values: ChatFormValues,
): ChatFormErrors {
  const errors: ChatFormErrors = {}
  for (const field of fields) {
    if (field.required && (values[field.key] ?? '').trim().length === 0) {
      errors[field.key] = CHAT_FORM_COPY.requiredError
    }
  }
  return errors
}

/** 组装提交值：仅保留 schema 声明的字段，去除首尾空白 */
export function collectChatFormValues(
  fields: readonly ChatFormField[],
  values: ChatFormValues,
): ChatFormValues {
  const result: ChatFormValues = {}
  for (const field of fields) {
    result[field.key] = (values[field.key] ?? '').trim()
  }
  return result
}
