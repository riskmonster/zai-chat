import { afterEach, describe, expect, it, vi } from 'vitest'

import { formatChatDayLabel, formatConversationTime } from '@/shared/lib/datetime'

describe('formatConversationTime', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('returns empty string for invalid input', () => {
    expect(formatConversationTime('not-a-date')).toBe('')
  })

  it('formats same-day timestamps as HH:mm', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-13T10:30:00'))
    expect(formatConversationTime('2026-12-13T08:05:00')).toBe('08:05')
  })

  it('formats other days as M/D', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-13T10:30:00'))
    expect(formatConversationTime('2026-11-30T23:59:00')).toBe('11/30')
  })
})

describe('formatChatDayLabel', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('labels today as 今天', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-13T10:30:00'))
    expect(formatChatDayLabel(new Date('2026-12-13T08:00:00'))).toBe('今天')
  })

  it('labels same-year other days with month, day and weekday', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-13T10:30:00'))
    // 2026-12-07 是星期一
    expect(formatChatDayLabel(new Date('2026-12-07T08:00:00'))).toBe('12月7日 星期一')
  })

  it('prefixes year for other-year dates', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-13T10:30:00'))
    // 2025-12-07 是星期日
    expect(formatChatDayLabel(new Date('2025-12-07T08:00:00'))).toBe('2025年12月7日 星期日')
  })
})
