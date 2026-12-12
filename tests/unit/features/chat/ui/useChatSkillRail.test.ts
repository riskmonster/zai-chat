import { act, renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { useChatSkillRail } from '@/features/chat/ui/chat-skill-rail/useChatSkillRail'

describe('useChatSkillRail', () => {
  it('exposes exactly the four lifestyle skills and marks the selected one', () => {
    const { result } = renderHook(() =>
      useChatSkillRail({
        selectedSkillId: 'food',
        disabled: false,
        onSelect: vi.fn(),
      }),
    )

    expect(result.current.skills.map((skill) => skill.id)).toEqual([
      'wear',
      'food',
      'home',
      'travel',
    ])
    expect(result.current.skills.filter((skill) => skill.isSelected)).toHaveLength(1)
    expect(result.current.skills[1]?.ariaLabel).toBe('饮食技能，已选择')
  })

  it('does not emit selection while the composer is locked', () => {
    const onSelect = vi.fn()
    const { result } = renderHook(() =>
      useChatSkillRail({
        selectedSkillId: null,
        disabled: true,
        onSelect,
      }),
    )

    act(() => {
      result.current.handleSelect('travel')
    })

    expect(onSelect).not.toHaveBeenCalled()
  })
})
