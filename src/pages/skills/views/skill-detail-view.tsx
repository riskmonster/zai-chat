import type { ReactElement } from 'react'

import { DetailLayout, Text, View } from '@/shared/ui/shell'
import { ListItem } from '@/shared/ui/list-item/ListItem'

import { SKILL_DETAIL_PAGE_COPY } from '../models/skill-detail.model'
import type { SkillDetailViewProps } from './skill-detail-view.model'

export default function SkillDetailView({ model, actions }: SkillDetailViewProps): ReactElement {
  const { skill, selectedSubSkill, isActionDisabled, isReady } = model

  if (!isReady) {
    return <View className='skill-detail-page' />
  }

  if (skill === null) {
    return (
      <View className='skill-detail-page skill-detail-page--empty'>
        <Text className='skill-detail-page__empty-title'>
          {SKILL_DETAIL_PAGE_COPY.notFoundTitle}
        </Text>
        <Text className='skill-detail-page__empty-hint'>{SKILL_DETAIL_PAGE_COPY.notFoundHint}</Text>
      </View>
    )
  }

  const actionParams: Record<string, string> = { entry: 'new', skill: skill.id }
  if (selectedSubSkill !== null) {
    actionParams.sub = selectedSubSkill.id
  }

  return (
    <DetailLayout
      mark={skill.mark}
      title={skill.name}
      description={skill.description}
      tone={skill.coverTone}
      actionLabel={SKILL_DETAIL_PAGE_COPY.startChatLabel}
      actionUrl='/package-chat/pages/chat/detail'
      actionParams={actionParams}
      actionDisabled={isActionDisabled}
    >
      <View className='skill-detail__extra'>
        <View className='skill-detail__card'>
          <Text className='skill-detail__desc'>{skill.description}</Text>
        </View>
        {skill.subSkills.length > 0 ? (
          <View className='skill-detail__subs'>
            {skill.subSkills.map((item) => (
              <ListItem
                key={item.id}
                className='skill-detail__sub-item'
                mark={item.name.slice(0, 1)}
                tone={skill.coverTone}
                title={item.name}
                description={item.description}
                selected={selectedSubSkill?.id === item.id}
                onPress={() => {
                  actions.selectSubSkill(item.id)
                }}
              />
            ))}
          </View>
        ) : null}
      </View>
    </DetailLayout>
  )
}
