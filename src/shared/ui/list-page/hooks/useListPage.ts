import type { ListPageController, ListPageProps } from '../models/list-page.model'

export function useListPage({
  isLoadingMore,
  hasMore,
  onLoadMore,
  empty = null,
  className = '',
  emptyClassName = '',
  children,
}: ListPageProps): ListPageController {
  return {
    model: {
      isLoadingMore,
      hasMore,
      empty,
      className,
      emptyClassName,
      children,
    },
    actions: {
      handleLoadMore: () => {
        onLoadMore?.()
      },
    },
  }
}
