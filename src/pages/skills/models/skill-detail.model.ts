import type { SkillCoverTone } from './skills-page.model'

export interface SkillSubSkillData {
  id: string
  name: string
  description: string
  placeholder?: string | undefined
  suggestions?: readonly string[] | undefined
}

export interface SkillDetailData {
  id: string
  mark: string
  name: string
  description: string
  coverTone: SkillCoverTone
  subSkills: readonly SkillSubSkillData[]
}

interface SkillDetailModel {
  /** 分类数据是否已加载完成 */
  isReady: boolean
  /** 路由 id 未命中时为 null，视图展示空态 */
  skill: SkillDetailData | null
  /** 当前选中的二级分类；未选中为 null */
  selectedSubSkill: SkillSubSkillData | null
  /** 二级分类选择弹层是否打开 */
  isSubPickerOpen: boolean
  /** 存在二级分类且未选中时，「对话」按钮禁用 */
  isActionDisabled: boolean
}

interface SkillDetailActions {
  openSubPicker: () => void
  closeSubPicker: () => void
  selectSubSkill: (subSkillId: string) => void
}

export interface SkillDetailPageController {
  model: SkillDetailModel
  actions: SkillDetailActions
}

export const SKILL_DETAIL_PAGE_COPY = {
  notFoundTitle: '技能不存在',
  notFoundHint: '它可能已下线，返回列表看看其他技能',
  startChatLabel: '对话',
  subPickerLabel: '选择具体场景',
  subPickerPlaceholder: '请选择二级分类',
  subPickerTitle: '选择场景',
} as const
