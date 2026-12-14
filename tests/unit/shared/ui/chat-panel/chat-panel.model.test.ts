import { describe, expect, it } from 'vitest'

import {
  CHAT_PANEL_THINKING,
  thinkingPercentForElapsed,
} from '@/shared/ui/chat-panel/models/chat-panel.model'

describe('thinkingPercentForElapsed', () => {
  it('starts at the initial percent and eases toward the cap', () => {
    expect(thinkingPercentForElapsed(0)).toBe(CHAT_PANEL_THINKING.initialPercent)
    expect(thinkingPercentForElapsed(-1)).toBe(CHAT_PANEL_THINKING.initialPercent)

    const early = thinkingPercentForElapsed(1000)
    const late = thinkingPercentForElapsed(60_000)
    expect(early).toBeGreaterThan(CHAT_PANEL_THINKING.initialPercent)
    expect(early).toBeLessThan(late)
    expect(late).toBe(CHAT_PANEL_THINKING.maxPercent)
  })

  it('never exceeds the cap', () => {
    expect(thinkingPercentForElapsed(Number.MAX_SAFE_INTEGER)).toBe(CHAT_PANEL_THINKING.maxPercent)
  })
})
