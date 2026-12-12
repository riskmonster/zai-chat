import type { ReactElement } from 'react'

import { Search } from '@/shared/ui/shell'

import type { SearchBarViewProps } from './search-bar-view.model'

export default function SearchBarView({ model, actions }: SearchBarViewProps): ReactElement {
  return (
    <Search
      clearable
      placeholder={model.placeholder}
      value={model.value}
      onChange={actions.handleChange}
      onSearch={actions.handleSearch}
    />
  )
}
