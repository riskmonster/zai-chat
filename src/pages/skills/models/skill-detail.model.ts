import { SKILL_COVER_TONES, type SkillCoverTone } from './skills-page.model'

export { SKILL_COVER_TONES }

export interface SkillDetailData {
  id: string
  mark: string
  name: string
  description: string
  coverTone: SkillCoverTone
}

interface SkillDetailModel {
  /** 路由 id 未命中时为 null，视图展示空态 */
  skill: SkillDetailData | null
}

export interface SkillDetailPageController {
  model: SkillDetailModel
}

export const SKILL_DETAIL_PAGE_COPY = {
  notFoundTitle: '技能不存在',
  notFoundHint: '它可能已下线，返回列表看看其他技能',
  startChatLabel: '对话',
} as const
