import type { ReactElement } from 'react'

import { Empty, Text, View } from '@/shared/ui/shell'
import { ListItem } from '@/shared/ui/list-item/ListItem'
import { SearchBar } from '@/shared/ui/search-bar/SearchBar'

import {
  SKILL_SWIPE_ACTIONS,
  SkillSwipeActionId,
  SKILLS_PAGE_COPY,
} from '../models/skills-page.model'
import type { SkillsViewProps } from './skills-view.model'

const chatActionId: string = SkillSwipeActionId.CHAT

export default function SkillsView({ model, actions }: SkillsViewProps): ReactElement {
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

      {model.isReady && model.isEmpty ? (
        <Empty className='skills-page__empty'>
          <Empty.Description>
            <Text className='skills-page__empty-title'>{SKILLS_PAGE_COPY.emptyTitle}</Text>
            <Text className='skills-page__empty-hint'>{SKILLS_PAGE_COPY.emptyHint}</Text>
          </Empty.Description>
        </Empty>
      ) : null}
      {model.isReady && !model.isEmpty ? (
        <View className='skills-list'>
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
        </View>
      ) : null}
    </View>
  )
}
