type ChatPanelEntryKind = 'history' | 'new'

export interface ChatPanelEntry {
  kind: ChatPanelEntryKind
  conversationId: string | null
  skillId: string | null
  /** 二级分类 id；仅 new 入口且 skillId 合法时生效 */
  subSkillId: string | null
  prompt: string
}

export interface ChatPanelEntryContext {
  entry: ChatPanelEntry
  /** 会话作用域标识：用于组件 key 与调试，history 各自唯一，new 为常量 */
  sessionKey: string
  /** 入口解析出的初始草稿 */
  initialPrompt: string
}

const CHAT_PANEL_ENTRY_PARAMS = {
  entry: 'entry',
  conversationId: 'conversationId',
  skill: 'skill',
  sub: 'sub',
  prompt: 'prompt',
} as const

function normalizeParam(value: string | undefined): string {
  if (value === undefined) {
    return ''
  }
  try {
    return decodeURIComponent(value)
  } catch {
    return value
  }
}

export function parseChatPanelEntry(
  params: Record<string, string | undefined>,
): ChatPanelEntryContext {
  const kindParam = normalizeParam(params[CHAT_PANEL_ENTRY_PARAMS.entry])
  const conversationId = normalizeParam(params[CHAT_PANEL_ENTRY_PARAMS.conversationId])
  const skillId = normalizeParam(params[CHAT_PANEL_ENTRY_PARAMS.skill])
  const subSkillId = normalizeParam(params[CHAT_PANEL_ENTRY_PARAMS.sub])
  const prompt = normalizeParam(params[CHAT_PANEL_ENTRY_PARAMS.prompt])

  let entry: ChatPanelEntry
  if (kindParam === 'history' && conversationId.length > 0) {
    entry = { kind: 'history', conversationId, skillId: null, subSkillId: null, prompt }
  } else {
    // new 入口允许携带 skill 与可选二级分类：全新会话 + 技能预设上下文。
    // skillId/subSkillId 原样透传，合法性由后端 GET /skills 目录与
    // 发送时的 SKILL_UNKNOWN/SKILL_SUB_UNKNOWN 校验兜底。
    const resolvedSkillId = skillId.length > 0 ? skillId : null
    entry = {
      kind: 'new',
      conversationId: null,
      skillId: resolvedSkillId,
      subSkillId: resolvedSkillId !== null && subSkillId.length > 0 ? subSkillId : null,
      prompt,
    }
  }

  let sessionKey = 'new'
  if (entry.kind === 'new' && entry.skillId !== null) {
    sessionKey = `new:skill:${entry.skillId}`
    if (entry.subSkillId !== null) {
      sessionKey += `:${entry.subSkillId}`
    }
  } else if (entry.kind === 'history') {
    sessionKey = `history:${entry.conversationId ?? ''}`
  }

  return { entry, sessionKey, initialPrompt: entry.prompt }
}

/**
 * 解析入口对应的会话 id：
 * - history：路由携带的会话 id
 * - new：null，首次发送时由 controller 懒创建
 */
export function resolveEntryConversationId(entry: ChatPanelEntry): string | null {
  return entry.kind === 'history' ? entry.conversationId : null
}
