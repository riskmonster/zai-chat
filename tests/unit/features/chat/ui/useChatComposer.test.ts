import { act, renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useChatComposer } from '@/features/chat/ui/chat-composer/useChatComposer'

const { taroMock } = vi.hoisted(() => ({
  taroMock: {
    showToast: vi.fn(),
    vibrateShort: vi.fn(),
  },
}))

vi.mock('@tarojs/taro', () => ({
  default: taroMock,
}))

describe('useChatComposer', () => {
  it('owns input, submit and success state', async () => {
    const onSubmit = vi.fn().mockResolvedValue(true)
    const { result } = renderHook(() =>
      useChatComposer({
        status: 'idle',
        onSubmit,
        onStop: vi.fn(),
      }),
    )

    act(() => {
      result.current.handleInput({ detail: { value: '你好' } })
    })
    expect(result.current.draft).toBe('你好')
    expect(result.current.canSubmit).toBe(true)

    act(() => {
      result.current.handlePrimaryAction()
    })

    await waitFor(() => {
      expect(result.current.draft).toBe('')
    })
    expect(onSubmit).toHaveBeenCalledWith('你好', null)
  })

  it('keeps the draft when submit is rejected', async () => {
    const { result } = renderHook(() =>
      useChatComposer({
        status: 'idle',
        onSubmit: vi.fn().mockResolvedValue(false),
        onStop: vi.fn(),
      }),
    )

    act(() => {
      result.current.handleInput({ detail: { value: '不要丢失' } })
    })
    act(() => {
      result.current.handlePrimaryAction()
    })

    await waitFor(() => {
      expect(result.current.isSubmitting).toBe(false)
    })
    expect(result.current.draft).toBe('不要丢失')
  })

  it('routes the primary action to stop while streaming', () => {
    const onStop = vi.fn()
    const { result } = renderHook(() =>
      useChatComposer({
        status: 'streaming',
        onSubmit: vi.fn(),
        onStop,
      }),
    )

    act(() => {
      result.current.handlePrimaryAction()
    })

    expect(result.current.isRunning).toBe(true)
    expect(onStop).toHaveBeenCalledOnce()
  })

  it('guards against duplicate submits before the next render', async () => {
    let resolveSubmit: ((accepted: boolean) => void) | undefined
    const onSubmit = vi.fn(
      () =>
        new Promise<boolean>((resolve) => {
          resolveSubmit = resolve
        }),
    )
    const { result } = renderHook(() =>
      useChatComposer({
        status: 'idle',
        onSubmit,
        onStop: vi.fn(),
      }),
    )

    act(() => {
      result.current.handleInput({ detail: { value: '只发送一次' } })
    })
    act(() => {
      result.current.handlePrimaryAction()
      result.current.handlePrimaryAction()
    })

    expect(onSubmit).toHaveBeenCalledOnce()
    act(() => {
      resolveSubmit?.(true)
    })
    await waitFor(() => {
      expect(result.current.isSubmitting).toBe(false)
    })
  })

  it('selects a lifestyle skill without sending and fills a suggestion', () => {
    const onSubmit = vi.fn()
    const { result } = renderHook(() =>
      useChatComposer({
        status: 'idle',
        onSubmit,
        onStop: vi.fn(),
      }),
    )

    act(() => {
      result.current.handleSelectSkill('food')
    })
    expect(result.current.selectedSkillId).toBe('food')
    expect(result.current.canSubmit).toBe(false)
    expect(onSubmit).not.toHaveBeenCalled()

    act(() => {
      result.current.handleSelectSuggestion('用现有食材做晚餐')
    })
    expect(result.current.draft).toBe('用现有食材做晚餐')
    expect(result.current.canSubmit).toBe(true)

    act(() => {
      result.current.handlePrimaryAction()
    })
    expect(onSubmit).toHaveBeenCalledWith('用现有食材做晚餐', 'food')
  })

  it('locks skill switching while a run is active', () => {
    const { result } = renderHook(() =>
      useChatComposer({
        status: 'streaming',
        onSubmit: vi.fn(),
        onStop: vi.fn(),
      }),
    )

    act(() => {
      result.current.handleSelectSkill('travel')
    })
    expect(result.current.selectedSkillId).toBeNull()
    expect(taroMock.showToast).toHaveBeenCalledWith({
      title: '当前正在生成，请先停止',
      icon: 'none',
    })
  })
})
