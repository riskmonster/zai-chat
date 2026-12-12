import type { ChatSkillId } from '../../model/chat-skills'

export interface ChatSkillRailProps {
  selectedSkillId: ChatSkillId | null
  disabled: boolean
  onSelect: (skillId: ChatSkillId) => void
}

export interface ChatSkillRailView {
  id: ChatSkillId
  shortLabel: string
  name: string
  isSelected: boolean
  ariaLabel: string
}

export interface ChatSkillRailActions {
  handleSelect: (skillId: ChatSkillId) => void
}

export type ChatSkillRailController = {
  skills: ChatSkillRailView[]
} & ChatSkillRailActions
