import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import ChatComposer from '@/features/chat/ui/chat-composer/ChatComposer'

const { taroMock } = vi.hoisted(() => ({
  taroMock: {
    showToast: vi.fn(),
    vibrateShort: vi.fn(),
  },
}))

vi.mock('@tarojs/taro', () => ({
  default: taroMock,
}))

vi.mock('@/shared/ui/shell', async () => {
  const React = await import('react')
  const View = ({ children, ...props }: React.HTMLAttributes<HTMLDivElement>) =>
    React.createElement('div', props, children)
  const Text = ({ children, ...props }: React.HTMLAttributes<HTMLSpanElement>) =>
    React.createElement('span', props, children)
  const Textarea = ({
    onChange,
    value,
    maxlength,
    ariaLabel,
    autoHeight: _autoHeight,
    showConfirmBar: _showConfirmBar,
    ...props
  }: {
    onChange?: (event: { detail: { value: string } }) => void
    value?: string
    maxlength?: number
    ariaLabel?: string
    autoHeight?: boolean
    showConfirmBar?: boolean
  }) =>
    React.createElement('textarea', {
      ...props,
      value,
      maxLength: maxlength,
      'aria-label': ariaLabel,
      onChange: (event) =>
        onChange?.({
          detail: {
            value: (event.target as HTMLTextAreaElement).value,
          },
        }),
    })
  const Button = ({
    ariaLabel,
    children,
    icon: _icon,
    loading: _loading,
    color: _color,
    shape: _shape,
    size: _size,
    ...props
  }: React.ButtonHTMLAttributes<HTMLButtonElement> & {
    icon?: React.ReactNode
    ariaLabel?: string
    loading?: boolean
    color?: string
    shape?: string
    size?: string
  }) =>
    React.createElement(
      'button',
      {
        ...props,
        'aria-label': ariaLabel,
      },
      children,
    )
  const ScrollView = ({
    children,
    scrollX: _scrollX,
    showScrollbar: _showScrollbar,
    ...props
  }: React.HTMLAttributes<HTMLDivElement> & {
    scrollX?: boolean
    showScrollbar?: boolean
  }) => React.createElement('div', props, children)
  const Tag = ({ children, ...props }: React.HTMLAttributes<HTMLSpanElement>) =>
    React.createElement('span', props, children)
  const SafeArea = (props: React.HTMLAttributes<HTMLDivElement>) =>
    React.createElement('div', props)
  const ActionSheet = ({
    open,
    actions,
    onClose: _onClose,
    onSelect,
    ...props
  }: {
    open?: boolean
    actions?: readonly { name?: string; value?: string }[]
    onClose?: (open: boolean) => void
    onSelect?: (action: { value?: string }) => void
  }) =>
    open === true
      ? React.createElement(
          'div',
          props,
          actions?.map((action) =>
            React.createElement(
              'button',
              {
                key: action.value,
                'aria-label': action.name,
                onClick: () => onSelect?.(action),
              },
              action.name,
            ),
          ),
        )
      : null
  const ArrowUp = () => React.createElement('span', { 'data-icon': 'send' })
  const StopCircle = () => React.createElement('span', { 'data-icon': 'stop' })
  const Add = () => React.createElement('span', { 'data-icon': 'add' })
  const Audio = () => React.createElement('span', { 'data-icon': 'audio' })
  const Photograph = () => React.createElement('span', { 'data-icon': 'camera' })

  return {
    ActionSheet,
    Add,
    ArrowUp,
    Audio,
    Button,
    Photograph,
    SafeArea,
    ScrollView,
    StopCircle,
    Tag,
    Text,
    Textarea,
    View,
  }
})

describe('ChatComposer', () => {
  it('clears the draft after a successful submit', async () => {
    const onSubmit = vi.fn().mockResolvedValue(true)
    render(
      <ChatComposer
        status='idle'
        onSubmit={onSubmit}
        onStop={vi.fn()}
      />,
    )
    const textarea = screen.getByRole('textbox', { name: '输入消息' })

    fireEvent.change(textarea, { target: { value: '你好' } })
    fireEvent.click(screen.getByLabelText('发送'))

    await waitFor(() => expect(textarea).toHaveValue(''))
    expect(onSubmit).toHaveBeenCalledWith('你好', null)
  })

  it('preserves the draft when submit fails', async () => {
    render(
      <ChatComposer
        status='idle'
        onSubmit={vi.fn().mockResolvedValue(false)}
        onStop={vi.fn()}
      />,
    )
    const textarea = screen.getByRole('textbox', { name: '输入消息' })

    fireEvent.change(textarea, { target: { value: '不要丢失' } })
    fireEvent.click(screen.getByLabelText('发送'))

    await waitFor(() => expect(textarea).toHaveValue('不要丢失'))
  })

  it('switches the primary action to stop while streaming', () => {
    const onStop = vi.fn()
    render(
      <ChatComposer
        status='streaming'
        onSubmit={vi.fn()}
        onStop={onStop}
      />,
    )

    fireEvent.click(screen.getByLabelText('停止'))

    expect(onStop).toHaveBeenCalledOnce()
  })

  it('selects a skill, fills a suggestion, and sends with skill context', async () => {
    const onSubmit = vi.fn().mockResolvedValue(true)
    render(
      <ChatComposer
        status='idle'
        onSubmit={onSubmit}
        onStop={vi.fn()}
      />,
    )

    fireEvent.click(screen.getByLabelText('饮食技能'))
    const textarea = screen.getByRole('textbox', { name: '输入消息' })
    expect(textarea).toHaveAttribute('placeholder', '说说人数、口味、忌口或现有食材')

    fireEvent.click(screen.getByText('用现有食材做晚餐'))
    expect(textarea).toHaveValue('用现有食材做晚餐')
    expect(onSubmit).not.toHaveBeenCalled()

    fireEvent.click(screen.getByLabelText('发送'))
    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith('用现有食材做晚餐', 'food')
    })
  })

  it('opens the tool sheet and reports unavailable capabilities explicitly', () => {
    render(
      <ChatComposer
        status='idle'
        onSubmit={vi.fn()}
        onStop={vi.fn()}
      />,
    )

    fireEvent.click(screen.getByLabelText('添加附件'))
    fireEvent.click(screen.getByLabelText('相册图片'))

    expect(taroMock.showToast).toHaveBeenCalledWith({
      title: '相册图片能力将在后续 API 接入后开放',
      icon: 'none',
    })
  })
})
