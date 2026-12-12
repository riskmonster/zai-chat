import { act, renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useChatMessageList } from '@/features/chat/ui/chat-message-list/useChatMessageList'

const { taroMock } = vi.hoisted(() => ({
  taroMock: {
    setClipboardData: vi.fn().mockResolvedValue(undefined),
    showShareMenu: vi.fn().mockResolvedValue(undefined),
    showToast: vi.fn().mockResolvedValue(undefined),
  },
}))

vi.mock('@tarojs/taro', () => ({
  default: taroMock,
}))

describe('useChatMessageList', () => {
  it('provides copy, speak, share and retry feedback actions', () => {
    const onRetry = vi.fn()
    const { result } = renderHook(() =>
      useChatMessageList({
        messages: [],
        isLoading: false,
        canRetry: true,
        errorMessage: '生成失败',
        onRetry,
        onSelectSuggestion: vi.fn(),
      }),
    )

    act(() => {
      result.current.handleCopy('回答内容')
      result.current.handleSpeak()
      result.current.handleShare()
      result.current.handleRetry()
    })

    expect(taroMock.setClipboardData).toHaveBeenCalledWith({ data: '回答内容' })
    expect(taroMock.showShareMenu).toHaveBeenCalledWith({ withShareTicket: true })
    expect(taroMock.showToast).toHaveBeenCalledWith({
      title: '朗读能力将在语音 API 接入后开放',
      icon: 'none',
    })
    expect(onRetry).toHaveBeenCalledOnce()
  })
})
