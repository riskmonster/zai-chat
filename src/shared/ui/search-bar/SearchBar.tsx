import type { ReactElement } from 'react'

import { useSearchBar } from './hooks/useSearchBar'
import type { SearchBarProps } from './models/search-bar.model'
import SearchBarView from './views/SearchBarView'

export function SearchBar(props: SearchBarProps): ReactElement {
  const controller = useSearchBar(props)

  return <SearchBarView {...controller} />
}
