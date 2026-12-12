import type { ReactElement } from 'react'

import { Button, Text, View } from '@/shared/ui/shell'

import type { ChatSkillRailProps } from './ChatSkillRail.model'
import { useChatSkillRail } from './useChatSkillRail'

import './chat-skill-rail.scss'

export default function ChatSkillRail(props: ChatSkillRailProps): ReactElement {
  const { disabled: isDisabled } = props
  const { skills, handleSelect } = useChatSkillRail(props)

  return (
    <View className='chat-skill-rail'>
      {skills.map((skill) => (
        <Button
          key={skill.id}
          ariaLabel={skill.ariaLabel}
          className={`chat-skill-rail__item${skill.isSelected ? ' is-selected' : ''}`}
          color={skill.isSelected ? 'primary' : 'default'}
          disabled={isDisabled}
          shape='round'
          size='small'
          variant={skill.isSelected ? 'contained' : 'outlined'}
          onClick={() => {
            handleSelect(skill.id)
          }}
        >
          <View className='chat-skill-rail__content'>
            <Text className='chat-skill-rail__mark'>{skill.shortLabel}</Text>
            <Text className='chat-skill-rail__name'>{skill.name}</Text>
          </View>
        </Button>
      ))}
    </View>
  )
}
