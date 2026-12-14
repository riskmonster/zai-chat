import type { ReactElement } from 'react'

import { View } from '@/shared/ui/shell'
import { ListItem } from '@/shared/ui/list-item/ListItem'
import { ListPage } from '@/shared/ui/list-page/ListPage'
import type { ListPageEmptyContent } from '@/shared/ui/list-page/models/list-page.model'
import { SearchBar } from '@/shared/ui/search-bar/SearchBar'

import {
  SKILL_SWIPE_ACTIONS,
  SkillSwipeActionId,
  SKILLS_PAGE_COPY,
} from '../models/skills-page.model'
import type { SkillsViewProps } from './skills-view.model'

const chatActionId: string = SkillSwipeActionId.CHAT

export default function SkillsView({ model, actions }: SkillsViewProps): ReactElement {
  const empty: ListPageEmptyContent | null = model.isEmpty
    ? { title: SKILLS_PAGE_COPY.emptyTitle, hint: SKILLS_PAGE_COPY.emptyHint }
    : null

  return (
    <View className='skills-page'>
      <View className='skills-page__search'>
        <SearchBar
          placeholder={SKILLS_PAGE_COPY.searchPlaceholder}
          value={model.query}
          onQueryChange={actions.updateQuery}
          onSubmit={actions.collapseSkillCards}
        />
      </View>

      {model.isReady ? (
        <ListPage
          className='skills-list'
          emptyClassName='skills-page__empty'
          hasMore={false}
          isLoadingMore={false}
          empty={empty}
        >
          {model.skills.map((skill) => (
            <ListItem
              key={skill.id}
              className='skills-swipe-cell'
              mark={skill.mark}
              tone={skill.coverTone}
              title={skill.name}
              description={skill.description}
              actions={SKILL_SWIPE_ACTIONS}
              open={model.expandedSkillId === skill.id ? 'right' : 'cell'}
              onSwipeOpen={(side) => {
                if (side === 'right') {
                  actions.toggleSkillCard(skill.id)
                }
              }}
              onSwipeClose={actions.collapseSkillCards}
              onAction={(actionId) => {
                if (actionId === chatActionId) {
                  actions.openChat(skill.id)
                } else {
                  actions.unlockSkill(skill.id)
                }
              }}
              onPress={() => {
                actions.openSkillDetail(skill.id)
              }}
            />
          ))}
        </ListPage>
      ) : null}
    </View>
  )
}
