import { create } from 'zustand'

import type { ChatSkill } from '@/shared/config/chat-skills'

import { fetchSkillCatalog } from './skill-catalog.service'

type SkillCatalogStatus = 'idle' | 'loading' | 'ready' | 'error'

interface SkillCatalogState {
  status: SkillCatalogStatus
  skills: readonly ChatSkill[]
  load: () => Promise<void>
}

/**
 * 后端技能目录共享 store（模块单例）：GET /skills 的唯一前端入口。
 * 技能 UI 元数据（名称/占位符/推荐语/二级分类）全部由后端下发，
 * 前端不做硬编码；目录随会话缓存，失败可重试。
 */
export const useSkillCatalogStore = create<SkillCatalogState>()((set, get) => ({
  status: 'idle',
  skills: [],
  load: async () => {
    const { status } = get()
    if (status === 'ready' || status === 'loading') {
      return
    }
    set({ status: 'loading' })
    try {
      const skills = await fetchSkillCatalog()
      set({ status: 'ready', skills })
    } catch {
      set({ status: 'error' })
    }
  },
}))
