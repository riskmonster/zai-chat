import type {
  Skill as SkillDto,
  SkillGreeting as SkillGreetingDto,
  SkillSubSkill as SkillSubSkillDto,
} from '@/generated/openapi/types'
import { skillsApi } from '@/shared/api/skills'

import type { ChatGreeting, ChatSkill, ChatSubSkill } from '@/shared/config/chat-skills'

function toChatGreeting(dto: SkillGreetingDto | null | undefined): ChatGreeting | undefined {
  if (dto === null || dto === undefined) {
    return undefined
  }
  return {
    title: dto.title,
    subtitle: dto.subtitle,
    steps: dto.steps.map((step) => ({
      title: step.title,
      hint: step.hint,
      prompt: step.prompt,
    })),
    capabilities: dto.capabilities.map((item) => ({
      label: item.label,
      description: item.description,
    })),
  }
}

function toChatSubSkill(dto: SkillSubSkillDto): ChatSubSkill {
  return {
    id: dto.id,
    name: dto.name,
    description: dto.description,
    placeholder: dto.placeholder,
    suggestions: dto.suggestions,
    greeting: toChatGreeting(dto.greeting),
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
    greeting: toChatGreeting(dto.greeting),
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
