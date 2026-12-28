import type { ReactElement } from 'react'

import { useSuggestionChips } from './hooks/useSuggestionChips'
import type { SuggestionChipsProps } from './models/suggestion-chips.model'
import SuggestionChipsView from './views/SuggestionChipsView'

export function SuggestionChips(props: SuggestionChipsProps): ReactElement {
  const controller = useSuggestionChips(props)

  return <SuggestionChipsView {...controller} />
}
