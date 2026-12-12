import type { SearchBarController, SearchBarProps } from '../models/search-bar.model'

export function useSearchBar({
  value,
  placeholder = '',
  onQueryChange,
  onSubmit,
}: SearchBarProps): SearchBarController {
  return {
    model: {
      value,
      placeholder,
    },
    actions: {
      handleChange: (event) => {
        onQueryChange(event.detail.value)
      },
      handleSearch: () => {
        onSubmit?.()
      },
    },
  }
}
