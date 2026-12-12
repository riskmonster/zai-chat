import { createStore, type StoreApi } from 'zustand'

interface LoginPageState {
  hasAcceptedPrivacy: boolean
  isSubmitting: boolean
  errorMessage: string
  setHasAcceptedPrivacy: (accepted: boolean) => void
  setIsSubmitting: (submitting: boolean) => void
  setErrorMessage: (message: string) => void
}

export function createLoginPageStore(): StoreApi<LoginPageState> {
  return createStore<LoginPageState>()((set) => ({
    hasAcceptedPrivacy: false,
    isSubmitting: false,
    errorMessage: '',
    setHasAcceptedPrivacy: (hasAcceptedPrivacy) => {
      set({ hasAcceptedPrivacy })
    },
    setIsSubmitting: (isSubmitting) => {
      set({ isSubmitting })
    },
    setErrorMessage: (errorMessage) => {
      set({ errorMessage })
    },
  }))
}
