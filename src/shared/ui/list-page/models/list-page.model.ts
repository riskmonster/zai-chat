import type { ReactNode } from 'react'

export interface ListPageEmptyContent {
  /** 空态主文案 */
  title: string
  /** 空态辅助说明，缺省不渲染 */
  hint?: string
  /** 空态插画预设，缺省为 default */
  image?: 'default' | 'error' | 'search' | 'network'
}

export interface ListPageProps {
  /** 上拉加载进行中，透传 List.loading */
  isLoadingMore: boolean
  /** 是否还有更多数据，透传 List.hasMore */
  hasMore: boolean
  /** 触底加载回调，透传 List.onLoad；hasMore 为 false 时不会触发 */
  onLoadMore?: () => void
  /**
   * 空态配置：非 null 时渲染 Empty 替代整个列表；
   * 由页面在数据 settled 后传入，加载中传 null 以保留骨架屏
   */
  empty?: ListPageEmptyContent | null
  /** 透传给 List 的类名 */
  className?: string
  /** 透传给 Empty 的类名；缺省回退 className */
  emptyClassName?: string
  children?: ReactNode
}

interface ListPageModel {
  isLoadingMore: boolean
  hasMore: boolean
  empty: ListPageEmptyContent | null
  className: string
  emptyClassName: string
  children?: ReactNode
}

interface ListPageActions {
  handleLoadMore: () => void
}

export interface ListPageController {
  model: ListPageModel
  actions: ListPageActions
}

export const LIST_PAGE_COPY = {
  loadingMore: '加载中…',
  noMore: '没有更多了',
} as const
