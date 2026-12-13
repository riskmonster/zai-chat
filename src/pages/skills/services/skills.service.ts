import { listSkillCategories } from '@/shared/api/skills'
import type { ChatSkill } from '@/shared/config/chat-skills'

export const skillsService = {
  listCategories: (): Promise<readonly ChatSkill[]> => listSkillCategories(),
}
