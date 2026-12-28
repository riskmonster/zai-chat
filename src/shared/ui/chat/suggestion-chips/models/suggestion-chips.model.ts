export interface SuggestionChipsProps {
  /** 建议文案列表；点击即作为用户消息发送 */
  suggestions: readonly string[]
  /** 点击回调；suggestion 为建议原文 */
  onPress: (suggestion: string) => void
  /** 外部禁用（如生成中） */
  disabled?: boolean | undefined
  className?: string | undefined
}

interface SuggestionChipsModel {
  suggestions: readonly string[]
  isDisabled: boolean
  className: string
}

interface SuggestionChipsActions {
  handlePress: (suggestion: string) => void
}

export interface SuggestionChipsController {
  model: SuggestionChipsModel
  actions: SuggestionChipsActions
}
