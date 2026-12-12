import { CHAT_SKILLS, type ChatSkillId } from '../../model/chat-skills'

import type {
  ChatSkillRailActions,
  ChatSkillRailController,
  ChatSkillRailProps,
  ChatSkillRailView,
} from './ChatSkillRail.model'

export function useChatSkillRail({
  selectedSkillId,
  disabled,
  onSelect,
}: ChatSkillRailProps): ChatSkillRailController {
  const skills: ChatSkillRailView[] = CHAT_SKILLS.map((skill) => ({
    id: skill.id,
    shortLabel: skill.shortLabel,
    name: skill.name,
    isSelected: skill.id === selectedSkillId,
    ariaLabel: `${skill.name}技能${skill.id === selectedSkillId ? '，已选择' : ''}`,
  }))
  const actions: ChatSkillRailActions = {
    handleSelect: (skillId: ChatSkillId) => {
      if (!disabled) {
        onSelect(skillId)
      }
    },
  }
  return { skills, ...actions }
}
