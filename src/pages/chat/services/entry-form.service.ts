import { skillsApi } from '@/shared/api/skills'
import type { ChatFormSchema } from '@/shared/ui/chat/form/models/chat-form.model'

import { toChatFormResult } from './chat-mapper'

/**
 * 技能入口表单领域薄路由层：GET /skills/{id}/entry-form 传输 +
 * FormResult → ChatFormSchema 归一化（与消息内 form 信封同一映射）。
 * 返回 undefined 表示该技能无入口表单（data 为 null 或结构非法）。
 */
export const entryFormService = {
  async getEntryForm(skillId: string, subSkillId?: string): Promise<ChatFormSchema | undefined> {
    const form = await skillsApi.getEntryForm(skillId, subSkillId)
    if (form === null) {
      return undefined
    }
    return toChatFormResult(form)
  },
}
