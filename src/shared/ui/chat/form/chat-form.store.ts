import { createStore, type StoreApi } from 'zustand'

import type { ChatFormErrors, ChatFormValues } from './models/chat-form.model'

interface ChatFormState {
  values: ChatFormValues
  errors: ChatFormErrors
  isSubmitting: boolean
  focusFieldKey: string | null
  activeSelectKey: string | null
  setValue: (key: string, value: string) => void
  setValues: (values: Record<string, unknown>) => void
  setErrors: (errors: ChatFormErrors) => void
  setFocusFieldKey: (key: string | null) => void
  setActiveSelectKey: (key: string | null) => void
  setIsSubmitting: (submitting: boolean) => void
}

export function createChatFormStore(): StoreApi<ChatFormState> {
  return createStore<ChatFormState>()((set) => ({
    values: {},
    errors: {},
    isSubmitting: false,
    focusFieldKey: null,
    activeSelectKey: null,
    setValue: (key, value) => {
      set((state) => ({
        values: { ...state.values, [key]: value },
        errors: { ...state.errors, [key]: '' },
        focusFieldKey: state.focusFieldKey === key ? null : state.focusFieldKey,
        activeSelectKey: null,
      }))
    },
    setValues: (values) => {
      const nextValues: ChatFormValues = {}
      for (const [key, value] of Object.entries(values)) {
        if (typeof value === 'string') {
          nextValues[key] = value
        }
      }
      set({
        values: nextValues,
        errors: {},
        focusFieldKey: null,
      })
    },
    setErrors: (errors) => {
      set({ errors })
    },
    setFocusFieldKey: (focusFieldKey) => {
      set({ focusFieldKey })
    },
    setActiveSelectKey: (activeSelectKey) => {
      set({ activeSelectKey })
    },
    setIsSubmitting: (isSubmitting) => {
      set({ isSubmitting })
    },
  }))
}
