import { create } from 'zustand'

import type { ChatSkill } from '@/shared/config/chat-skills'

export type SkillCatalogStatus = 'idle' | 'loading' | 'ready' | 'error'

interface SkillCatalogState {
  status: SkillCatalogStatus
  skills: readonly ChatSkill[]
  beginRefresh: () => void
  applyCatalog: (skills: readonly ChatSkill[]) => void
  markRefreshFailed: () => void
}

/**
 * 后端技能目录共享 store（模块单例）：GET /skills 的唯一前端入口。
 * 技能 UI 元数据（名称/占位符/推荐语/二级分类）全部由后端下发，
 * 前端不做硬编码。网络副作用由 useSkillCatalog 承担，本 store 只保存
 * 可序列化状态并执行同步 transition。
 */
export const useSkillCatalogStore = create<SkillCatalogState>()((set) => ({
  status: 'idle',
  skills: [],
  beginRefresh: () => {
    set((state) => ({
      status: state.skills.length > 0 ? 'ready' : 'loading',
    }))
  },
  applyCatalog: (skills) => {
    set({ status: 'ready', skills })
  },
  markRefreshFailed: () => {
    set((state) => ({
      status: state.skills.length > 0 ? 'ready' : 'error',
    }))
  },
}))
