import type {
  Skill as SkillDto,
  SkillSubSkill as SkillSubSkillDto,
} from '@/generated/openapi/types'
import { skillsApi } from '@/shared/api/skills'

import type { ChatSkill, ChatSubSkill } from '@/shared/config/chat-skills'

function toChatSubSkill(dto: SkillSubSkillDto): ChatSubSkill {
  return {
    id: dto.id,
    name: dto.name,
    description: dto.description,
    placeholder: dto.placeholder,
    suggestions: dto.suggestions,
  }
}

function toChatSkill(dto: SkillDto): ChatSkill {
  return {
    id: dto.id,
    shortLabel: dto.shortLabel,
    name: dto.name,
    description: dto.description,
    placeholder: dto.placeholder,
    suggestions: dto.suggestions,
    subSkills: dto.subSkills.map(toChatSubSkill),
    paramsSchema: dto.paramsSchema,
  }
}

/**
 * 技能目录领域薄路由层：transport 调用 + DTO→领域映射，
 * 供 skill-catalog.store 跨页面共享，不感知 store 与 UI。
 */
export async function fetchSkillCatalog(): Promise<readonly ChatSkill[]> {
  const catalog = await skillsApi.listSkills()
  return catalog.items.map(toChatSkill)
}
