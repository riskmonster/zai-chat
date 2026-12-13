import { useEffect, useState } from 'react'
import { Router } from 'tarojs-router-next'
import { useStore } from 'zustand'

import { useRequireAuth } from '@/shared/auth/auth-hooks'
import type { ChatSkill } from '@/shared/config/chat-skills'

import type {
  SkillDetailData,
  SkillDetailPageController,
  SkillSubSkillData,
} from '../models/skill-detail.model'
import { SKILL_COVER_TONES } from '../models/skills-page.model'
import { skillsService } from '../services/skills.service'
import { createSkillDetailPageStore } from '../store/skill-detail-page.store'

export function useSkillDetailPage(): SkillDetailPageController {
  const routeParams = Router.getParams<{ id?: string }>()
  useRequireAuth()
  const routeSkillId = routeParams.id ?? ''
  const [categories, setCategories] = useState<readonly ChatSkill[] | null>(null)
  const [pageStore] = useState(() => createSkillDetailPageStore())
  const selectedSubSkillId = useStore(pageStore, (state) => state.selectedSubSkillId)
  const isSubPickerOpen = useStore(pageStore, (state) => state.isSubPickerOpen)

  useEffect(() => {
    let isMounted = true
    void skillsService.listCategories().then((items) => {
      if (isMounted) {
        setCategories(items)
      }
    })
    return () => {
      isMounted = false
    }
  }, [])

  const skillIndex = (categories ?? []).findIndex((skill) => skill.id === routeSkillId)
  const source = skillIndex >= 0 ? categories?.[skillIndex] : undefined
  const skill: SkillDetailData | null =
    source === undefined
      ? null
      : {
          id: source.id,
          mark: source.shortLabel,
          name: source.name,
          description: source.description,
          coverTone: SKILL_COVER_TONES[skillIndex % SKILL_COVER_TONES.length] ?? 'neutral',
          subSkills: source.subSkills.map((item): SkillSubSkillData => ({
            id: item.id,
            name: item.name,
            description: item.description,
            placeholder: item.placeholder,
            suggestions: item.suggestions,
          })),
        }

  const selectedSubSkill =
    skill === null || selectedSubSkillId === null
      ? null
      : (skill.subSkills.find((item) => item.id === selectedSubSkillId) ?? null)
  const isActionDisabled = skill !== null && skill.subSkills.length > 0 && selectedSubSkill === null

  return {
    model: {
      isReady: categories !== null,
      skill,
      selectedSubSkill,
      isSubPickerOpen,
      isActionDisabled,
    },
    actions: {
      openSubPicker: () => {
        pageStore.getState().openSubPicker()
      },
      closeSubPicker: () => {
        pageStore.getState().closeSubPicker()
      },
      selectSubSkill: (subSkillId) => {
        pageStore.getState().selectSubSkill(subSkillId)
      },
    },
  }
}
