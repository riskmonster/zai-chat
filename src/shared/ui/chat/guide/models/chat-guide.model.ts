/** 首进引导契约：结构对齐后端 ui.guide / SkillGuide（docs/api/openapi.yaml） */

export interface ChatGuideStep {
  title: string
  description?: string | undefined
}

/** 问候语 + 分步引导 + 「开始问答」CTA；序号由组件渲染派生，不占契约字段 */
export interface ChatGuideSchema {
  title?: string | undefined
  description?: string | undefined
  steps: readonly ChatGuideStep[]
  ctaLabel?: string | undefined
}

export const CHAT_GUIDE_COPY = {
  defaultCtaLabel: '开始问答',
} as const

export interface ChatGuideProps {
  guide: ChatGuideSchema
  /** 「开始问答」CTA 回调；缺省时按钮仅作视觉锚点 */
  onStart?: (() => void) | undefined
}

interface ChatGuideModel {
  guide: ChatGuideSchema
}

interface ChatGuideActions {
  handleStart: () => void
}

export interface ChatGuideController {
  model: ChatGuideModel
  actions: ChatGuideActions
}
