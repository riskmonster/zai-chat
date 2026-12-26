import { useState } from 'react'
import { useStore } from 'zustand'

import { createChatFormStore } from '../chat-form.store'
import {
  collectChatFormValues,
  validateChatForm,
  type ChatFormErrors,
  type ChatFormProps,
  type ChatFormValues,
} from '../models/chat-form.model'

export interface ChatFormController {
  values: ChatFormValues
  errors: ChatFormErrors
  isSubmitting: boolean
  focusFieldKey: string | null
  activeSelectKey: string | null
  setValue: (key: string, value: string) => void
  setValues: (values: Record<string, unknown>) => void
  toggleSelect: (key: string) => void
  submit: () => void
}

export function useChatForm(props: ChatFormProps): ChatFormController {
  const { form, onSubmit, disabled: isDisabled = false } = props
  const [formStore] = useState(() => createChatFormStore())
  const values = useStore(formStore, (state) => state.values)
  const errors = useStore(formStore, (state) => state.errors)
  const isSubmitting = useStore(formStore, (state) => state.isSubmitting)
  const focusFieldKey = useStore(formStore, (state) => state.focusFieldKey)
  const activeSelectKey = useStore(formStore, (state) => state.activeSelectKey)

  const setValue = (key: string, value: string) => {
    formStore.getState().setValue(key, value)
  }

  const setValues = (nextValues: Record<string, unknown>) => {
    formStore.getState().setValues(nextValues)
  }

  const toggleSelect = (key: string) => {
    formStore.getState().setActiveSelectKey(activeSelectKey === key ? null : key)
  }

  const submit = () => {
    const store = formStore.getState()
    if (store.isSubmitting || isDisabled) {
      return
    }
    const nextErrors = validateChatForm(form.fields, store.values)
    store.setErrors(nextErrors)
    const firstInvalidField = form.fields.find((field) => nextErrors[field.key] !== undefined)
    store.setFocusFieldKey(firstInvalidField?.key ?? null)
    if (Object.keys(nextErrors).length > 0) {
      return
    }
    store.setIsSubmitting(true)
    void (async () => {
      try {
        await onSubmit(collectChatFormValues(form.fields, store.values))
      } finally {
        formStore.getState().setIsSubmitting(false)
      }
    })()
  }

  return {
    values,
    errors,
    isSubmitting,
    focusFieldKey,
    activeSelectKey,
    setValue,
    setValues,
    toggleSelect,
    submit,
  }
}
