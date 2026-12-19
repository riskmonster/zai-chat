import { createStore, type StoreApi } from 'zustand'

import type { ChatFormErrors, ChatFormValues } from './models/chat-form.model'

interface ChatFormState {
  values: ChatFormValues
  errors: ChatFormErrors
  isSubmitting: boolean
  setValue: (key: string, value: string) => void
  setErrors: (errors: ChatFormErrors) => void
  setIsSubmitting: (submitting: boolean) => void
}

export function createChatFormStore(): StoreApi<ChatFormState> {
  return createStore<ChatFormState>()((set) => ({
    values: {},
    errors: {},
    isSubmitting: false,
    setValue: (key, value) => {
      set((state) => ({
        values: { ...state.values, [key]: value },
        errors: { ...state.errors, [key]: '' },
      }))
    },
    setErrors: (errors) => {
      set({ errors })
    },
    setIsSubmitting: (isSubmitting) => {
      set({ isSubmitting })
    },
  }))
}
