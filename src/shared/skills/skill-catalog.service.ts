import type {
  Skill as SkillDto,
  SkillGuide as SkillGuideDto,
  SkillSubSkill as SkillSubSkillDto,
} from '@/generated/openapi/types'
import { skillsApi } from '@/shared/api/skills'
import type {
  ChatGuideSchema,
  ChatGuideStep,
  ChatSkill,
  ChatSubSkill,
} from '@/shared/config/chat-skills'

function toChatGuideSteps(
  steps: readonly { title: string; description?: string | undefined }[] | undefined,
): readonly ChatGuideStep[] {
  return (steps ?? [])
    .filter((step) => step.title.trim().length > 0)
    .map((step) => ({
      title: step.title,
      description: step.description ?? undefined,
    }))
}

function toChatGuide(dto: SkillGuideDto | null | undefined): ChatGuideSchema | undefined {
  if (dto === null || dto === undefined) {
    return undefined
  }
  const steps = toChatGuideSteps(dto.steps)
  if (steps.length === 0) {
    return undefined
  }
  return {
    title: dto.title !== undefined && dto.title.length > 0 ? dto.title : undefined,
    description:
      dto.description !== undefined && dto.description.length > 0 ? dto.description : undefined,
    steps,
    ctaLabel: dto.ctaLabel !== undefined && dto.ctaLabel.length > 0 ? dto.ctaLabel : undefined,
  }
}

function toChatSubSkill(dto: SkillSubSkillDto): ChatSubSkill {
  return {
    id: dto.id,
    name: dto.name,
    description: dto.description,
    placeholder: dto.placeholder,
    suggestions: dto.suggestions,
    guide: toChatGuide(dto.guide),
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
    guide: toChatGuide(dto.guide),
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
