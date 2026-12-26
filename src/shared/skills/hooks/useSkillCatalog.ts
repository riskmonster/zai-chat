import { useStore } from 'zustand'

import { filterVisibleChatSkills } from '@/shared/config/chat-skills'
import { useSkillCatalogStore, type SkillCatalogStatus } from '@/shared/skills/skill-catalog.store'

import { fetchSkillCatalog } from '../skill-catalog.service'

export interface SkillCatalogController {
  status: SkillCatalogStatus
  skills: ReturnType<typeof useSkillCatalogStore.getState>['skills']
  refresh: () => Promise<void>
}

let activeRefresh: Promise<void> | null = null

async function refreshSkillCatalog(): Promise<void> {
  if (activeRefresh !== null) {
    return activeRefresh
  }
  useSkillCatalogStore.getState().beginRefresh()
  const operation = fetchSkillCatalog()
    .then((skills) => {
      useSkillCatalogStore.getState().applyCatalog(filterVisibleChatSkills(skills))
    })
    .catch(() => {
      useSkillCatalogStore.getState().markRefreshFailed()
    })
    .finally(() => {
      activeRefresh = null
    })
  activeRefresh = operation
  return operation
}

/**
 * 读取后端技能目录并提供强制刷新。页面 hook 在 useDidShow 中调用 refresh，
 * 以便后端热更新后无需冷启动小程序即可更新 UI 元数据。
 */
export function useSkillCatalog(): SkillCatalogController {
  const status = useStore(useSkillCatalogStore, (state) => state.status)
  const skills = useStore(useSkillCatalogStore, (state) => state.skills)

  return { status, skills, refresh: refreshSkillCatalog }
}
