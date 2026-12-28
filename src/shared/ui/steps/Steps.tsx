import type { ReactElement } from 'react'

import { useSteps } from './hooks/useSteps'
import type { StepsProps } from './models/steps.model'
import StepsView from './views/StepsView'

export function Steps(props: StepsProps): ReactElement {
  const controller = useSteps(props)

  return <StepsView {...controller} />
}
