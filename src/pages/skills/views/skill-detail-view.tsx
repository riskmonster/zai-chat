import type { ReactElement } from 'react'

import { ArrowRight, Close, DetailLayout, List, Popup, Text, View } from '@/shared/ui/shell'
import { ListItem } from '@/shared/ui/list-item/ListItem'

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
          <View className='skill-detail__sub-picker'>
            <View className='skill-detail__sub-picker-header'>
              <Text className='skill-detail__sub-picker-title'>
                {SKILL_DETAIL_PAGE_COPY.subPickerTitle}
              </Text>
              <Close
                className='skill-detail__sub-picker-close'
                onClick={actions.closeSubPicker}
              />
            </View>
            <List>
              {skill.subSkills.map((item) => (
                <ListItem
                  key={item.id}
                  className='skill-detail__sub-item'
                  mark={item.name.slice(0, 1)}
                  tone={skill.coverTone}
                  title={item.name}
                  description={item.description}
                  onPress={() => {
                    actions.selectSubSkill(item.id)
                    actions.closeSubPicker()
                  }}
                />
              ))}
            </List>
          </View>
        </Popup>
      </View>
    </DetailLayout>
  )
}
