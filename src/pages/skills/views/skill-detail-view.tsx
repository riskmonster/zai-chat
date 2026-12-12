import type { ReactElement } from 'react'

import { DetailLayout, Text, View } from '@/shared/ui/shell'

import { SKILL_DETAIL_PAGE_COPY } from '../models/skill-detail.model'
import type { SkillDetailViewProps } from './skill-detail-view.model'

export default function SkillDetailView({ model }: SkillDetailViewProps): ReactElement {
  const { skill } = model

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

  return (
    <DetailLayout
      mark={skill.mark}
      title={skill.name}
      description={skill.description}
      tone={skill.coverTone}
      actionLabel={SKILL_DETAIL_PAGE_COPY.startChatLabel}
      actionUrl='/pages/chat/detail'
      actionParams={{ entry: 'new', skill: skill.id }}
    />
  )
}
