import { Router } from 'tarojs-router-next'

import { useRequireAuth } from '@/features/auth/public'
import { CHAT_SKILLS } from '@/features/chat/public'

import {
  SKILL_COVER_TONES,
  type SkillDetailData,
  type SkillDetailPageController,
} from '../models/skill-detail.model'

export function useSkillDetailPage(): SkillDetailPageController {
  const routeParams = Router.getParams<{ id?: string }>()
  useRequireAuth()
  const routeSkillId = routeParams.id ?? ''

  const skillIndex = CHAT_SKILLS.findIndex((skill) => skill.id === routeSkillId)
  const source = skillIndex >= 0 ? CHAT_SKILLS[skillIndex] : undefined
  const skill: SkillDetailData | null =
    source === undefined
      ? null
      : {
          id: source.id,
          mark: source.shortLabel,
          name: source.name,
          description: source.placeholder,
          coverTone: SKILL_COVER_TONES[skillIndex % SKILL_COVER_TONES.length] ?? 'neutral',
        }

  return {
    model: { skill },
  }
}
