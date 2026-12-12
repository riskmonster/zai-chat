export type ChatSkillId = 'wear' | 'food' | 'home' | 'travel'

export interface ChatSkill {
  id: ChatSkillId
  shortLabel: string
  name: string
  placeholder: string
  suggestions: readonly string[]
}

export const CHAT_SKILLS = [
  {
    id: 'wear',
    shortLabel: '衣',
    name: '穿搭',
    placeholder: '描述场合、天气，或上传想搭配的单品',
    suggestions: ['今天通勤怎么穿', '帮我整理一周穿搭', '这件衣服适合什么场合'],
  },
  {
    id: 'food',
    shortLabel: '食',
    name: '饮食',
    placeholder: '说说人数、口味、忌口或现有食材',
    suggestions: ['用现有食材做晚餐', '推荐附近清淡餐厅', '制定一周减脂餐'],
  },
  {
    id: 'home',
    shortLabel: '住',
    name: '居住',
    placeholder: '说说预算、通勤、房屋情况或你想解决的问题',
    suggestions: ['比较两个租房方案', '给我一份验房清单', '小户型怎么收纳'],
  },
  {
    id: 'travel',
    shortLabel: '行',
    name: '出行',
    placeholder: '说说出发地、日期、预算和同行人数',
    suggestions: ['规划周末两天一夜行程', '比较高铁和飞机方案', '安排一条城市散步路线'],
  },
] as const satisfies readonly ChatSkill[]

export function findChatSkill(skillId: ChatSkillId | null): ChatSkill | null {
  if (skillId === null) {
    return null
  }
  return CHAT_SKILLS.find((skill) => skill.id === skillId) ?? null
}
