import { useMemo, useState } from 'react'
import { useStore } from 'zustand'

import { groupCatalogByLang, type ChatEntryGuideProps } from '../models/chat-entry-guide.model'
import { createChatEntryGuideStore } from '../stores/chat-entry-guide.store'
import type {
  ChatEntryGuideActions,
  ChatEntryGuideController,
  ChatEntryGuideModel,
} from '../views/chat-entry-guide-view.model'

export function useChatEntryGuide(props: ChatEntryGuideProps): ChatEntryGuideController {
  const { greeting, catalog, onStepPress, onCatalogItemPress } = props
  const [guideStore] = useState(() => createChatEntryGuideStore())
  const expandedDisciplines = useStore(guideStore, (state) => state.expandedDisciplines)
  const catalogGroups = useMemo(
    () => (catalog === undefined ? undefined : groupCatalogByLang(catalog)),
    [catalog],
  )

  const model: ChatEntryGuideModel = {
    greeting,
    catalog,
    catalogGroups,
    expandedDisciplines,
  }

  const actions: ChatEntryGuideActions = {
    toggleDiscipline: (key) => {
      guideStore.getState().toggleDiscipline(key)
    },
    pressStep: (prompt) => {
      onStepPress?.(prompt)
    },
    pressCatalogItem: (selection) => {
      onCatalogItemPress?.(selection)
    },
  }

  return { model, actions }
}
