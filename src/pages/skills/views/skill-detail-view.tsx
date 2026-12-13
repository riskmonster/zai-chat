import type { ReactElement } from 'react'

import { ArrowRight, Cascader, DetailLayout, Popup, Text, View } from '@/shared/ui/shell'

import { SKILL_DETAIL_PAGE_COPY } from '../models/skill-detail.model'
import type { SkillDetailViewProps } from './skill-detail-view.model'

export default function SkillDetailView({ model, actions }: SkillDetailViewProps): ReactElement {
  const { skill, selectedSubSkill, isSubPickerOpen, isActionDisabled, isReady } = model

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
  const pickerValueClass =
    selectedSubSkill === null
      ? 'skill-detail__picker-value skill-detail__picker-value--placeholder'
      : 'skill-detail__picker-value'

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
          <View className='skill-detail__card skill-detail__card--picker'>
            <View
              className='skill-detail__picker'
              onClick={actions.openSubPicker}
            >
              <View className='skill-detail__picker-text'>
                <Text className='skill-detail__picker-label'>
                  {SKILL_DETAIL_PAGE_COPY.subPickerLabel}
                </Text>
                <Text className={pickerValueClass}>
                  {selectedSubSkill?.name ?? SKILL_DETAIL_PAGE_COPY.subPickerPlaceholder}
                </Text>
              </View>
              <ArrowRight />
            </View>
            {selectedSubSkill !== null ? (
              <Text className='skill-detail__picker-hint'>{selectedSubSkill.description}</Text>
            ) : null}
          </View>
        ) : null}
        <Popup
          open={isSubPickerOpen}
          placement='bottom'
          rounded
          closeOnClickBackdrop
          onClose={actions.closeSubPicker}
        >
          <Cascader
            className='skill-detail__cascader'
            title={SKILL_DETAIL_PAGE_COPY.subPickerTitle}
            showHeader
            placeholder={skill.name}
            options={skill.subSkills.map((item) => ({ value: item.id, label: item.name }))}
            value={selectedSubSkill === null ? [] : [selectedSubSkill.id]}
            onChange={(values) => {
              const subSkillId = values[0]
              if (typeof subSkillId === 'string' && subSkillId.length > 0) {
                actions.selectSubSkill(subSkillId)
              }
            }}
          />
        </Popup>
      </View>
    </DetailLayout>
  )
}
