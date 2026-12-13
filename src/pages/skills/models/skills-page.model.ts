type SkillAccessStatus = 'open' | 'locked'

interface SkillAccess {
  status: SkillAccessStatus
  /** 解锁条件说明（如价格、观看广告等），status 为 locked 时展示 */
  hint?: string
}

export type SkillCoverTone = 'primary' | 'secondary' | 'accent' | 'neutral'

/** 卡片 mark 底色令牌，按技能顺序循环取色 */
export const SKILL_COVER_TONES: readonly SkillCoverTone[] = [
  'primary',
  'secondary',
  'accent',
  'neutral',
] as const

export interface SkillCardData {
  id: string
  mark: string
  name: string
  description: string
  coverTone: SkillCoverTone
  access: SkillAccess
}

export enum SkillSwipeActionId {
  CHAT = 'chat',
  UNLOCK = 'unlock',
}

type SkillActionTone = 'primary' | 'accent'

export interface SkillSwipeAction {
  id: SkillSwipeActionId
  label: string
  tone: SkillActionTone
}

export const SKILL_SWIPE_ACTIONS: readonly SkillSwipeAction[] = [
  { id: SkillSwipeActionId.CHAT, label: '对话', tone: 'primary' },
  { id: SkillSwipeActionId.UNLOCK, label: '解锁', tone: 'accent' },
] as const

interface SkillsPageModel {
  query: string
  /** 已按 query 过滤的技能卡片 */
  skills: readonly SkillCardData[]
  /** 分类数据是否已加载完成；未完成时视图不渲染列表与空态 */
  isReady: boolean
  isEmpty: boolean
  /** 当前展开操作区的卡片 id；同一时刻至多一张 */
  expandedSkillId: string | null
}

interface SkillsPageActions {
  updateQuery: (query: string) => void
  toggleSkillCard: (skillId: string) => void
  collapseSkillCards: () => void
  openSkillDetail: (skillId: string) => void
  openChat: (skillId: string) => void
  unlockSkill: (skillId: string) => void
}

export interface SkillsPageController {
  model: SkillsPageModel
  actions: SkillsPageActions
}

export const SKILLS_PAGE_COPY = {
  searchPlaceholder: '搜索技能',
  sectionTitle: '对话技能',
  sectionHint: '选择一个技能，开始对话',
  emptyTitle: '没有找到相关技能',
  emptyHint: '换个关键词试试',
} as const

function matchesSkillQuery(card: SkillCardData, query: string): boolean {
  const keyword = query.trim().toLowerCase()
  if (keyword === '') {
    return true
  }
  return [card.mark, card.name, card.description].some((text) =>
    text.toLowerCase().includes(keyword),
  )
}

export function filterSkillCards(
  cards: readonly SkillCardData[],
  query: string,
): readonly SkillCardData[] {
  return cards.filter((card) => matchesSkillQuery(card, query))
}
