import { describe, expect, it } from 'vitest'

import type { ChatFormField } from '@/shared/ui/chat/models/chat-content.model'
import {
  CHAT_FORM_COPY,
  collectChatFormValues,
  resolveChatSelectPresentation,
  validateChatForm,
} from '@/shared/ui/chat/form/models/chat-form.model'

const fields: ChatFormField[] = [
  { key: 'name', label: '姓名', type: 'text', required: true },
  { key: 'note', label: '备注', type: 'textarea', required: false },
  { key: 'level', label: '等级', type: 'select', required: true, options: ['初级', '高级'] },
]

describe('validateChatForm', () => {
  it('flags missing required fields only', () => {
    const errors = validateChatForm(fields, { name: '  ', note: 'x' })
    expect(errors.name).toBe(CHAT_FORM_COPY.requiredError)
    expect(errors.level).toBe(CHAT_FORM_COPY.requiredError)
    expect(errors.note).toBeUndefined()
  })

  it('passes when all required fields are filled', () => {
    const errors = validateChatForm(fields, { name: '小翟', level: '初级' })
    expect(errors).toEqual({})
  })
})

describe('collectChatFormValues', () => {
  it('keeps only schema keys and trims values', () => {
    const values = collectChatFormValues(fields, {
      name: '  小翟  ',
      note: ' 备注 ',
      level: '高级',
      extra: 'should-be-dropped',
    })
    expect(values).toEqual({ name: '小翟', note: '备注', level: '高级' })
  })

  it('defaults missing keys to empty string', () => {
    const values = collectChatFormValues(fields, { name: '小翟' })
    expect(values.note).toBe('')
    expect(values.level).toBe('')
  })
})

describe('resolveChatSelectPresentation', () => {
  it('uses chips for a small option set', () => {
    expect(resolveChatSelectPresentation(['中文', '日本語'])).toBe('chips')
  })

  it('uses a two-column grid for medium option sets', () => {
    expect(resolveChatSelectPresentation(['一', '二', '三', '四', '五'])).toBe('grid')
  })

  it('uses a collapsible picker for large option sets', () => {
    expect(
      resolveChatSelectPresentation(Array.from({ length: 18 }, (_, index) => String(index))),
    ).toBe('picker')
  })
})
