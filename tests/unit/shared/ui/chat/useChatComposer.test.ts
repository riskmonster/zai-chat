import { act, renderHook, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useChatComposer } from '@/shared/ui/chat/composer/hooks/useChatComposer'

const { showToastMock } = vi.hoisted(() => ({
  showToastMock: vi.fn(),
}))

vi.mock('@tarojs/taro', () => ({
  default: {
    showToast: showToastMock,
    getRecorderManager: () => ({
      onStop: vi.fn(),
      onError: vi.fn(),
      onInterruptionBegin: vi.fn(),
      start: vi.fn(),
      stop: vi.fn(),
    }),
  },
}))

describe('useChatComposer primary action', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    showToastMock.mockResolvedValue(undefined)
  })

  it('submits trimmed text through the send button and clears the draft', async () => {
    const onSubmit = vi.fn().mockResolvedValue(true)
    const onStop = vi.fn()
    const { result } = renderHook(() => useChatComposer({ onSubmit, onStop }))

    expect(result.current.model.canSubmit).toBe(false)

    act(() => {
      result.current.actions.handleInput({ detail: { value: '  你好  ' } })
    })
    expect(result.current.model.canSubmit).toBe(true)

    act(() => {
      result.current.actions.handlePrimaryAction()
    })

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith('你好')
    })
    await waitFor(() => {
      expect(result.current.model.draft).toBe('')
    })
    expect(onStop).not.toHaveBeenCalled()
  })

  it('turns the send button into a stop action while running', () => {
    const onSubmit = vi.fn().mockResolvedValue(true)
    const onStop = vi.fn()
    const { result } = renderHook(() => useChatComposer({ runState: 'running', onSubmit, onStop }))

    act(() => {
      result.current.actions.handleInput({ detail: { value: '继续写' } })
    })
    act(() => {
      result.current.actions.handlePrimaryAction()
    })

    expect(onStop).toHaveBeenCalledTimes(1)
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('ignores the send button while the draft is blank', () => {
    const onSubmit = vi.fn().mockResolvedValue(true)
    const { result } = renderHook(() => useChatComposer({ onSubmit }))

    act(() => {
      result.current.actions.handleInput({ detail: { value: '   ' } })
    })
    act(() => {
      result.current.actions.handlePrimaryAction()
    })

    expect(onSubmit).not.toHaveBeenCalled()
    expect(result.current.model.canSubmit).toBe(false)
  })
})
