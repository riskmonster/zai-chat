import { renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useListPage } from '@/shared/ui/list-page/hooks/useListPage'

describe('useListPage', () => {
  it('passes list state through to the model', () => {
    const { result } = renderHook(() =>
      useListPage({
        isLoadingMore: true,
        hasMore: true,
        empty: { title: '空', hint: '提示' },
        className: 'list-cls',
        emptyClassName: 'empty-cls',
      }),
    )

    expect(result.current.model).toMatchObject({
      isLoadingMore: true,
      hasMore: true,
      empty: { title: '空', hint: '提示' },
      className: 'list-cls',
      emptyClassName: 'empty-cls',
    })
  })

  it('defaults empty to null and forwards load-more callback', () => {
    const onLoadMore = vi.fn()
    const { result } = renderHook(() =>
      useListPage({ isLoadingMore: false, hasMore: false, onLoadMore }),
    )

    expect(result.current.model.empty).toBeNull()

    result.current.actions.handleLoadMore()
    expect(onLoadMore).toHaveBeenCalledTimes(1)
  })

  it('tolerates missing load-more callback', () => {
    const { result } = renderHook(() => useListPage({ isLoadingMore: false, hasMore: false }))

    expect(() => {
      result.current.actions.handleLoadMore()
    }).not.toThrow()
  })
})
