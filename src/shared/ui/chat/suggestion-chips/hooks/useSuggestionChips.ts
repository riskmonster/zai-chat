import type {
  SuggestionChipsController,
  SuggestionChipsProps,
} from '../models/suggestion-chips.model'

export function useSuggestionChips({
  suggestions,
  onPress,
  disabled = false,
  className = '',
}: SuggestionChipsProps): SuggestionChipsController {
  return {
    model: {
      suggestions,
      isDisabled: disabled,
      className,
    },
    actions: {
      handlePress: (suggestion: string) => {
        if (!disabled) {
          onPress(suggestion)
        }
      },
    },
  }
}
