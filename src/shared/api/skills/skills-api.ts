import { CHAT_SKILLS, type ChatSkill } from '@/shared/config/chat-skills'

/**
 * 技能分类目录传输层（mock 实现）。
 * 后端 GET /skills 端点落地后，替换为 generated client 调用并补 DTO→领域映射，
 * 返回类型与本函数签名保持一致，调用方零改动。
 */
export function listSkillCategories(): Promise<readonly ChatSkill[]> {
  return Promise.resolve(CHAT_SKILLS)
}
