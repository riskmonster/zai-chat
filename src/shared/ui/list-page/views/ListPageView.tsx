import type { ReactElement, ReactNode } from 'react'

import { Empty, List, Loading, Text } from '@/shared/ui/shell'

import '@/styles/shared/ui/list-page/index.scss'

import { LIST_PAGE_COPY } from '../models/list-page.model'
import type { ListPageViewProps } from './list-page-view.model'

export default function ListPageView({ model, actions }: ListPageViewProps): ReactElement {
  const emptyClassName = model.emptyClassName.length > 0 ? model.emptyClassName : model.className

  if (model.empty !== null) {
    return (
      <Empty className={emptyClassName}>
        <Empty.Image src={model.empty.image ?? 'default'} />
        <Empty.Description>
          <Text className='list-page__empty-title'>{model.empty.title}</Text>
          {model.empty.hint !== undefined && model.empty.hint.length > 0 ? (
            <Text className='list-page__empty-hint'>{model.empty.hint}</Text>
          ) : null}
        </Empty.Description>
      </Empty>
    )
  }

  let placeholder: ReactNode = null
  if (model.isLoadingMore) {
    placeholder = <Loading>{LIST_PAGE_COPY.loadingMore}</Loading>
  } else if (!model.hasMore) {
    placeholder = <Text className='list-page__no-more'>{LIST_PAGE_COPY.noMore}</Text>
  }

  return (
    <List
      className={model.className}
      loading={model.isLoadingMore}
      hasMore={model.hasMore}
      onLoad={actions.handleLoadMore}
    >
      {model.children}
      <List.Placeholder>{placeholder}</List.Placeholder>
    </List>
  )
}
