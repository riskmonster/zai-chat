export interface ChatGuideStep {
  title: string
  hint: string
  /** 点击步骤注入输入框的草稿文案 */
  prompt: string
}

export interface ChatCapability {
  label: string
  description: string
}

/** 技能入口打招呼块：后端 ui.greeting 下发，空态组件渲染，不落库 */
export interface ChatGreeting {
  title: string
  subtitle: string
  steps: readonly ChatGuideStep[]
  capabilities: readonly ChatCapability[]
}

/** 首进引导 Tour 步骤：target 为页面元素 id，content 为气泡文案 */
export interface ChatTourStep {
  target: string
  content: string
  placement: string
}

export interface ChatSubSkill {
  id: string
  name: string
  description: string
  placeholder?: string
  suggestions?: readonly string[]
  greeting?: ChatGreeting | undefined
  tourSteps?: readonly ChatTourStep[] | undefined
}

export interface ChatSkill {
  id: string
  shortLabel: string
  name: string
  /** 详情页顶部描述文案 */
  description: string
  /** 一级兜底输入框占位；二级可通过 placeholder 覆盖 */
  placeholder: string
  suggestions: readonly string[]
  /** 二级分类；详情页级联选择的数据源 */
  subSkills: readonly ChatSubSkill[]
  /** 后端下发的 params_schema（JSON Schema）；表单值→params 收敛的键契约 */
  paramsSchema?: Record<string, unknown>
  greeting?: ChatGreeting | undefined
  tourSteps?: readonly ChatTourStep[] | undefined
}

export interface ChatSkillPreset {
  /** 一级 skill_id，用于 API 与会话归属 */
  id: string
  /** 展示名：选中二级时为「一级 · 二级」 */
  name: string
  placeholder: string
  suggestions: readonly string[]
  greeting?: ChatGreeting | undefined
  tourSteps?: readonly ChatTourStep[] | undefined
}

/** 前端新会话入口暂时只开放文献技能；后端目录仍保留其他技能以便灰度恢复。 */
const FRONTEND_VISIBLE_SKILL_IDS = ['literature'] as const

export function filterVisibleChatSkills(skills: readonly ChatSkill[]): readonly ChatSkill[] {
  const visibleIds = new Set<string>(FRONTEND_VISIBLE_SKILL_IDS)
  return skills.filter((skill) => visibleIds.has(skill.id))
}

/**
 * 解析路由入口的技能预设：skillId 为一级分类，subSkillId 为可选二级分类。
 * 二级命中时覆盖 placeholder/suggestions/greeting，否则回退一级默认值。
 * 目录数据由后端 GET /skills 下发（见 shared/skills/skill-catalog.store）。
 */
export function resolveChatSkillPreset(
  skills: readonly ChatSkill[],
  skillId: string | null,
  subSkillId: string | null,
): ChatSkillPreset | undefined {
  if (skillId === null) {
    return undefined
  }
  const category = skills.find((skill) => skill.id === skillId)
  if (category === undefined) {
    return undefined
  }
  const subSkill =
    subSkillId === null ? undefined : category.subSkills.find((item) => item.id === subSkillId)
  return {
    id: category.id,
    name: subSkill === undefined ? category.name : `${category.name} · ${subSkill.name}`,
    placeholder: subSkill?.placeholder ?? category.placeholder,
    suggestions: subSkill?.suggestions ?? category.suggestions,
    greeting: subSkill?.greeting ?? category.greeting,
    tourSteps: subSkill?.tourSteps ?? category.tourSteps,
  }
}
