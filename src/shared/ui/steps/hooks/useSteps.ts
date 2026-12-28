import type { StepsController, StepsProps } from '../models/steps.model'
import { resolveStepsIndex } from '../models/steps.model'

export function useSteps({
  items,
  currentIndex,
  direction = 'horizontal',
  alternativeLabel = false,
  onStepPress,
  className = '',
}: StepsProps): StepsController {
  return {
    model: {
      items,
      currentIndex: resolveStepsIndex(items.length, currentIndex),
      direction,
      alternativeLabel,
      className,
    },
    actions: {
      handleStepPress: (index) => {
        onStepPress?.(index)
      },
    },
  }
}
