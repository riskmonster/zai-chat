import type {
  Skill as SkillDto,
  SkillSubSkill as SkillSubSkillDto,
  SkillTourStep as SkillTourStepDto,
} from '@/generated/openapi/types'
import { skillsApi } from '@/shared/api/skills'

import type { ChatSkill, ChatSubSkill, ChatTourStep } from '@/shared/config/chat-skills'

function toChatTourSteps(
  steps: readonly SkillTourStepDto[] | undefined,
): readonly ChatTourStep[] | undefined {
  if (steps === undefined || steps.length === 0) {
    return undefined
  }
  return steps.map((step) => ({
    target: step.target,
    content: step.content,
    placement: step.placement,
  }))
}

function toChatSubSkill(dto: SkillSubSkillDto): ChatSubSkill {
  return {
    id: dto.id,
    name: dto.name,
    description: dto.description,
    placeholder: dto.placeholder,
    suggestions: dto.suggestions,
    tourSteps: toChatTourSteps(dto.tourSteps),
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
    tourSteps: toChatTourSteps(dto.tourSteps),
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
