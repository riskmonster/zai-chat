import { describe, expect, it } from 'vitest'

import { resolveStepsIndex } from '@/shared/ui/steps/models/steps.model'

describe('resolveStepsIndex', () => {
  it('returns -1 for empty item list', () => {
    expect(resolveStepsIndex(0, 2)).toBe(-1)
  })

  it('clamps negative index to -1', () => {
    expect(resolveStepsIndex(3, -5)).toBe(-1)
  })

  it('keeps -1 as not-started state', () => {
    expect(resolveStepsIndex(3, -1)).toBe(-1)
  })

  it('clamps overflow index to last step', () => {
    expect(resolveStepsIndex(3, 10)).toBe(2)
  })

  it('passes through valid index', () => {
    expect(resolveStepsIndex(3, 1)).toBe(1)
  })
})
