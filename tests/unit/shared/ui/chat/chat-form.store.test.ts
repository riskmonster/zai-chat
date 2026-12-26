import { describe, expect, it } from 'vitest'

import { createChatFormStore } from '@/shared/ui/chat/form/chat-form.store'

describe('chatFormStore', () => {
  it('replaces string values and clears transient validation state', () => {
    const store = createChatFormStore()
    store.getState().setErrors({ name: '该项为必填' })
    store.getState().setFocusFieldKey('name')

    store.getState().setValues({ name: '小翟', ignored: 42 })

    expect(store.getState().values).toEqual({ name: '小翟' })
    expect(store.getState().errors).toEqual({})
    expect(store.getState().focusFieldKey).toBeNull()
  })

  it('closes the expanded select after choosing an option', () => {
    const store = createChatFormStore()
    store.getState().setActiveSelectKey('discipline')

    store.getState().setValue('discipline', '内科学')

    expect(store.getState().values.discipline).toBe('内科学')
    expect(store.getState().activeSelectKey).toBeNull()
  })
})
