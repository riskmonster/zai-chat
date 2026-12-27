import { useState } from 'react'
import { useStore } from 'zustand'

import type { ChatEntryGuideProps } from '../models/chat-entry-guide.model'
import { createChatEntryGuideStore } from '../stores/chat-entry-guide.store'
import type {
  ChatEntryGuideActions,
  ChatEntryGuideController,
  ChatEntryGuideModel,
} from '../views/chat-entry-guide-view.model'

export function useChatEntryGuide(props: ChatEntryGuideProps): ChatEntryGuideController {
  const { greeting, catalog, onStepPress } = props
  const [guideStore] = useState(() => createChatEntryGuideStore())
  const expandedDisciplines = useStore(guideStore, (state) => state.expandedDisciplines)

  const model: ChatEntryGuideModel = {
    greeting,
    catalog,
    expandedDisciplines,
  }

  const actions: ChatEntryGuideActions = {
    toggleDiscipline: (name) => {
      guideStore.getState().toggleDiscipline(name)
    },
    pressStep: (prompt) => {
      onStepPress?.(prompt)
    },
  }

  return { model, actions }
}
