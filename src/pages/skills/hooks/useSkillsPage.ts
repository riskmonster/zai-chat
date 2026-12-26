import Taro, { useDidShow } from '@tarojs/taro'
import { useState } from 'react'
import { Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'
import { useSkillCatalog } from '@/shared/skills/hooks/useSkillCatalog'

import {
  filterSkillCards,
  SKILL_COVER_TONES,
  type SkillCardData,
  type SkillsPageController,
} from '../models/skills-page.model'
import { createSkillsPageStore } from '../store/skills-page.store'

export function useSkillsPage(): SkillsPageController {
  useRequireAuth()
  const [pageStore] = useState(() => createSkillsPageStore())
  const { status, skills: catalogSkills, refresh } = useSkillCatalog()
  const categories = status === 'ready' ? catalogSkills : null
  const query = useStore(pageStore, (state) => state.query)
  const expandedSkillId = useStore(pageStore, (state) => state.expandedSkillId)

  useDidShow(() => {
    void refresh()
  })

  const cards: readonly SkillCardData[] = (categories ?? []).map((skill, index) => ({
    id: skill.id,
    mark: skill.shortLabel,
    name: skill.name,
    description: skill.description,
    coverTone: SKILL_COVER_TONES[index % SKILL_COVER_TONES.length] ?? 'neutral',
    access: { status: 'open' },
  }))

  const skills = filterSkillCards(cards, query)

  const updateQuery = (nextQuery: string) => {
    pageStore.getState().updateQuery(nextQuery)
  }

  const toggleSkillCard = (skillId: string) => {
    pageStore.getState().toggleSkillCard(skillId)
  }

  const collapseSkillCards = () => {
    pageStore.getState().collapseSkillCards()
  }

  const openSkillDetail = (skillId: string) => {
    void Router.navigate({ url: '/package-mine/pages/skills/detail' }, { params: { id: skillId } })
  }

  const openChat = (skillId: string) => {
    void Router.navigate(
      { url: '/package-chat/pages/chat/detail' },
      { params: { entry: 'new', skill: skillId } },
    )
  }

  const unlockSkill = (skillId: string) => {
    const card = cards.find((item) => item.id === skillId)
    void Taro.showToast({
      title: card === undefined ? '解锁功能即将上线' : `「${card.name}」解锁功能即将上线`,
      icon: 'none',
    })
  }

  return {
    model: {
      query,
      skills,
      isEmpty: categories !== null && skills.length === 0,
      isReady: categories !== null,
      expandedSkillId,
    },
    actions: {
      updateQuery,
      toggleSkillCard,
      collapseSkillCards,
      openSkillDetail,
      openChat,
      unlockSkill,
    },
  }
}
