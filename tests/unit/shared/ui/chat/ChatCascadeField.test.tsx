import { render } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { ChatCascadeField } from '@/shared/ui/chat/form/fields/ChatCascadeField'
import type { ChatFormField } from '@/shared/ui/chat/models/chat-content.model'

const { CascaderFieldMock } = vi.hoisted(() => ({
  CascaderFieldMock: vi.fn(),
}))

vi.mock('@/shared/ui/cascader-field/CascaderField', () => ({
  CascaderField: CascaderFieldMock,
}))

vi.mock('@/shared/ui/shell', async () => {
  const React = await import('react')
  function Text(props: Record<string, unknown>) {
    return React.createElement('text', props)
  }
  function View(props: Record<string, unknown>) {
    return React.createElement('view', props)
  }
  return { Text, View }
})

const CASCADE_FIELD: ChatFormField = {
  key: 'scope',
  label: '语言 / 学科 / 文献',
  type: 'cascade',
  required: true,
  levels: [
    { key: 'lang', label: '语言', options: ['中文', '日本語'] },
    { key: 'discipline', label: '学科', optionsFrom: 'corpus.disciplines' },
  ],
}

describe('ChatCascadeField', () => {
  it('renders the shared cascader with the inline variant for the chat area', () => {
    CascaderFieldMock.mockReturnValue(null)

    render(
      <ChatCascadeField
        disabled={false}
        error=''
        field={CASCADE_FIELD}
        isFocused={false}
        value='["中文"]'
        onChange={vi.fn()}
        resolveOptions={vi.fn()}
      />,
    )

    expect(CascaderFieldMock).toHaveBeenCalledTimes(1)
    expect(CascaderFieldMock.mock.calls[0]?.[0]).toMatchObject({
      variant: 'inline',
      label: '语言 / 学科 / 文献',
      placeholder: '请选择',
    })
  })
})
